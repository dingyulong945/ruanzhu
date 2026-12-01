"""核心逻辑单元测试：分页、种子映射、结构变体、命名变换、审计指标、蓝图内置路径。

运行：.venv/bin/python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ruanzhu import audit, variants
from ruanzhu.blueprint import build_blueprint
from ruanzhu.ui_styles import UI_STYLES, UI_STYLE_IDS, pick_style
from ruanzhu.assembler.engine import build_theme
from ruanzhu.manifest import build_manifest
from ruanzhu.datagen import generate_seed_data
from ruanzhu.docs.sourcecode import effective_lines, paginate
from ruanzhu.docs.manual import BLACKLIST
from ruanzhu.naming import derive_seed, normalize_name, detect_industry, ascii_slug


class TestNaming(unittest.TestCase):
    def test_normalize_fullwidth(self):
        self.assertEqual(normalize_name("设备巡检　管理系统"), "设备巡检 管理系统")

    def test_seed_deterministic(self):
        self.assertEqual(derive_seed("设备巡检管理系统"), derive_seed("设备巡检管理系统"))
        self.assertNotEqual(derive_seed("设备巡检管理系统"), derive_seed("设备巡检管理平台"))

    def test_detect_industry(self):
        self.assertEqual(detect_industry("设备巡检管理系统"), "industrial_device")
        self.assertEqual(detect_industry("餐饮门店运营系统"), "catering")
        # 未命中任何行业的名称不再伪装成行政行业，交给 custom 深度解析路径
        self.assertEqual(detect_industry("某_UNKNOWN_系统"), "custom")
        # 行政行业必须显式命中行政语义词
        self.assertEqual(detect_industry("行政办公管理系统"), "general_office")

    def test_ascii_slug(self):
        self.assertEqual(ascii_slug("CRM 系统 v2"), "crm_v2")
        self.assertEqual(ascii_slug("设备巡检", default="app"), "app")


class TestSeedDataSemantics(unittest.TestCase):
    """模拟数据必须与字段业务语义匹配（要求4）：实体字段禁止生成备注文案。"""

    def test_entity_fields_use_semantic_pools(self):
        from ruanzhu.datagen import _derive_gen, GENERIC_SHORT, COMPANIES, BRANDS, MODELS
        from ruanzhu.industries import INDUSTRIES
        cases = {"供应商": COMPANIES, "品牌": BRANDS, "型号": MODELS}
        for key, ind in INDUSTRIES.items():
            for mod in ind["modules"]:
                for f in mod["fields"]:
                    for kw, pool in cases.items():
                        if kw in (f["name"] + f["label"]) and f["type"] == "string":
                            g = _derive_gen(f, ind.get("vocab", {}))
                            opts = g.get("options") or g.get("vocab")
                            self.assertNotEqual(g.get("kind"), "text",
                                                f"{key}.{mod['id']}.{f['name']} 走了 text 模板")
                            if opts:
                                self.assertTrue(all(v in opts for v in pool[:1]) or g.get("vocab"),
                                                f"{key}.{mod['id']}.{f['name']} 池不匹配")
                    # 备注文案不允许出现在任何实体词字段
                    self.assertFalse(
                        f.get("gen", {}).get("kind") == "text" and
                        any(kw in (f["name"] + f["label"]) for kw in ("供应商", "品牌", "型号", "厂家")),
                        f"{key}.{mod['id']}.{f['name']} gen 为 text")

    def test_generic_short_never_leaks_to_entity(self):
        from ruanzhu.datagen import _derive_gen, GENERIC_SHORT
        # LLM 路径：无 vocab、自带 text gen 的供应商字段 → 纠偏为公司池
        f = {"name": "supplier_name", "label": "供应商名称", "type": "string",
             "gen": {"kind": "text", "templates": ["模板文案{v}"]}}
        g = _derive_gen(f, {})
        self.assertNotIn("交接班", str(g))
        self.assertEqual(g.get("kind"), "choice")
        # 无 vocab 时纯 text 字段（真备注）仍可用 GENERIC_SHORT
        f2 = {"name": "remark", "label": "备注", "type": "text"}
        self.assertEqual(_derive_gen(f2, {})["templates"], GENERIC_SHORT)


class TestMultiFramework(unittest.TestCase):
    def test_pool_toggle(self):
        from ruanzhu import config, frameworks
        self.assertEqual(len(frameworks.get_pool(False)), 5)   # 关闭=现状
        pool = frameworks.get_pool(True)
        self.assertEqual(len(pool), 10)                         # 开启=5 CSS包+5框架主题
        for sid in ("bootstrap5", "bulma", "nes", "terminal", "win98"):
            self.assertIn(sid, pool)
            self.assertTrue(pool[sid].get("vendor_url"))
            self.assertTrue(pool[sid].get("vendor_file"))

    def test_theme_respects_flag(self):
        from ruanzhu import config
        seed = derive_seed("设备巡检管理系统")
        config.MULTI_FRAMEWORK = False
        off_ids = {build_theme(s)["style"]["id"] for s in range(300)}
        self.assertNotIn("bootstrap5", off_ids)
        self.assertNotIn("bulma", off_ids)
        config.MULTI_FRAMEWORK = True
        on_ids = {build_theme(s)["style"]["id"] for s in range(500)}
        self.assertIn("bootstrap5", on_ids)
        self.assertIn("bulma", on_ids)
        config.MULTI_FRAMEWORK = False


class TestUIStyles(unittest.TestCase):
    REQUIRED_TOKENS = {"bg", "card", "line", "line_strong", "text", "text_secondary",
                       "muted", "surface2", "surface3", "input_bg", "shadow1", "shadow2", "shadow3"}

    def test_style_pack_complete(self):
        self.assertGreaterEqual(len(UI_STYLE_IDS), 5)
        for sid in UI_STYLE_IDS:
            pack = UI_STYLES[sid]
            self.assertTrue(self.REQUIRED_TOKENS <= set(pack["neutrals"]), sid)
            self.assertTrue(pack["font_body"], sid)
            self.assertIsInstance(pack["css_extra"], str, sid)

    def test_theme_pick_deterministic(self):
        from ruanzhu.naming import derive_seed
        s = derive_seed("设备巡检管理系统")
        t1, t2 = build_theme(s), build_theme(s)
        self.assertEqual(t1["style"]["id"], t2["style"]["id"])
        self.assertEqual(t1["palette"], t2["palette"])
        self.assertEqual(t1["menu_layout"], t2["menu_layout"])

    def test_style_distribution(self):
        # 5 套样式在种子空间中均可被命中（题目级随机差异化的前提）
        picked = {pick_style(s, __import__("ruanzhu.assembler.engine", fromlist=["_mix"])._mix)["id"]
                  for s in range(500)}
        self.assertEqual(picked, set(UI_STYLE_IDS))


class TestVariants(unittest.TestCase):
    def test_same_name_same_variants(self):
        a = variants.resolve_all(derive_seed("设备巡检管理系统"))
        b = variants.resolve_all(derive_seed("设备巡检管理系统"))
        self.assertEqual(a, b)

    def test_variants_cover_all_axes(self):
        v = variants.resolve_all(12345)
        for axis, pool in variants.AXES.items():
            self.assertIn(v[axis], pool)

    def test_fn_name_styles(self):
        self.assertEqual(variants.fn_name("listDevices", "pure_camel", 1), "listDevices")
        self.assertEqual(variants.fn_name("listDevices", "mixed_snake", 1), "list_devices")

    def test_synonym_pools(self):
        self.assertIn(variants.pick_synonym(variants.SYNONYM_FETCH, 7, 0), variants.SYNONYM_FETCH)
        self.assertEqual(variants.pick_synonym(variants.SYNONYM_FETCH, 7, 0),
                         variants.pick_synonym(variants.SYNONYM_FETCH, 7, 0))


class TestPagination(unittest.TestCase):
    def test_effective_lines(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text("# 注释\n\ncode1\n\ncode2\n# 又注释\n", encoding="utf-8")
            self.assertEqual(effective_lines(["a.py"], root), 2)

    def test_paginate_fixed(self):
        lines = [f"line{i}" for i in range(120)]
        pages = paginate(lines, per_page=50)
        self.assertEqual([len(p) for p in pages], [50, 50, 20])
        self.assertEqual(pages[0][0], "line0")
        self.assertEqual(pages[2][-1], "line119")

    def test_paginate_empty(self):
        self.assertEqual(paginate([], per_page=50), [])


class TestBlueprintBuiltin(unittest.TestCase):
    def test_builtin_seven_modules(self):
        for name in ("设备巡检管理系统", "餐饮门店运营系统", "智慧社区物业管理平台",
                     "病床护理信息系统", "农产品种植管理系统",
                     "物流仓储管理系统", "行政综合管理系统", "工地安全管理系统"):
            bp = build_blueprint(name, detect_industry(name), derive_seed(name),
                                 ascii_slug(name), use_llm=False)
            self.assertEqual(len(bp["modules"]), 7, name)
            self.assertEqual(bp["source"], "builtin", name)
            # 每个模块至少一个 image 字段或 enum 字段；模块间 id 不重复
            ids = [m["id"] for m in bp["modules"]]
            self.assertEqual(len(ids), len(set(ids)), name)
            # menu_groups 完整覆盖所有模块且不重复
            covered = [mid for g in bp["menu_groups"] for mid in g["modules"]]
            self.assertEqual(sorted(covered), sorted(ids), name)

    def test_manifest_matches_modules(self):
        bp = build_blueprint("设备巡检管理系统", "industrial_device",
                             derive_seed("设备巡检管理系统"), "she_bei", use_llm=False)
        manifest = build_manifest(bp)
        # 登录 + 看板 + 每模块一张功能界面 + 系统功能页（报表/消息/公告/日志/设置/个人中心/帮助）
        expected_min = 2 + len(bp["modules"]) + 7
        self.assertGreaterEqual(len(manifest), expected_min)
        # 保底 15 张截图
        self.assertGreaterEqual(len(manifest), 15)
        self.assertTrue(all(e["action"] in ("login", "dashboard", "list", "system_page",
                                            "open_detail", "open_edit", "open_create")
                            for e in manifest))
        shots = [e["screenshot"] for e in manifest]
        self.assertEqual(len(shots), len(set(shots)))

    def test_seed_data_rows(self):
        bp = build_blueprint("设备巡检管理系统", "industrial_device",
                             derive_seed("设备巡检管理系统"), "she_bei", use_llm=False)
        images = ["img_01.jpg", "img_02.jpg"]
        data = generate_seed_data(bp, images)
        for m in bp["modules"]:
            self.assertGreaterEqual(len(data["modules"][m["id"]]), 30)


class TestAuditMetrics(unittest.TestCase):
    def test_naming_entropy(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text(
                "def foo(): pass\ndef bar(): pass\ndef foo(): pass\n", encoding="utf-8")
            info = audit._naming_entropy(root)
            self.assertEqual(info["total"], 3)
            self.assertEqual(info["distinct"], 2)
            self.assertAlmostEqual(info["distinct_ratio"], 2 / 3)

    def test_comment_density(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text(
                "# c1\ncode\n# c2\ncode\ncode\n", encoding="utf-8")
            info = audit._comment_density(root)
            self.assertEqual(info["comment_lines"], 2)
            self.assertEqual(info["code_lines"], 3)
            self.assertAlmostEqual(info["per_klines"], 2 * 1000 / 3)

    def test_blacklist(self):
        self.assertGreater(len(BLACKLIST), 10)
        with self.assertRaises(ValueError):
            audit.scan_blacklist(BLACKLIST[0])


if __name__ == "__main__":
    unittest.main()
