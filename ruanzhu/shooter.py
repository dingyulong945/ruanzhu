"""阶段6：manifest 驱动截图（Playwright headless chromium）。任一失败整体失败。"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout


class ShootError(RuntimeError):
    pass


IMG_OK_JS = "Array.from(document.images).filter(i => i.getAttribute('src')).every(i => i.complete && i.naturalWidth > 0)"
FONTS_OK_JS = "document.fonts.status === 'loaded'"
# DOM 稳定检测：MutationObserver 监听节点/属性变更，连续 400ms 无任何变更才算渲染完成；
# 持续变更超过 3s 则放弃等待避免卡死。Promise 供 page.evaluate 直接 await。
DOM_STABLE_JS = """
() => new Promise(resolve => {
    let timer = null, start = Date.now();
    const done = () => { obs.disconnect(); resolve(true); };
    const obs = new MutationObserver(() => {
        if (Date.now() - start > 3000) { done(); return; }
        clearTimeout(timer); timer = setTimeout(done, 400);
    });
    obs.observe(document.documentElement, {childList: true, subtree: true, attributes: true});
    timer = setTimeout(done, 400);
})
"""

# 锚点选择器契约：生成端模板内嵌 data-shot 语义锚点（与样式类名解耦），
# 后面的字符串为兼容旧结构的回退选择器。
ANCHOR = {
    "login":     ['[data-shot="login"] input[name=username]', "#username"],
    "dashboard": ['[data-shot="dashboard"] .metric-card', ".metric-card"],
    "list":      ['[data-shot="table"] tbody tr, [data-shot="table"] .row-card',
                  ".table-list tbody tr",
                  '[data-shot="table"], .empty-tip'],  # 空数据列表兜底
    "create":    ['[data-shot="create"]', "#add-btn"],
    "edit":      ['[data-shot="row-edit"]', ".act-edit"],
    "delete":    ['[data-shot="row-delete"]', ".act-del"],
    "detail":    ['[data-shot="row-detail"]', ".act-view"],
    "detail_pg": ['[data-shot="detail"]', ".detail-page"],
    "edit_modal": ['[data-shot="edit-modal"].show', "#edit-modal.show"],
    "del_modal":  ['[data-shot="del-modal"].show', "#del-modal.show"],
    "export":    ['[data-shot="export"]', "#export-btn"],
}


def _wait_anchor(page, key: str, timeout: int = 8000):
    """等待任一锚点选择器可见：优先 data-shot 语义锚点，回退到样式选择器。
    样式变体（主题/布局差异）不影响锚点命中，保证截图流程稳定。"""
    for sel in ANCHOR[key]:
        try:
            page.wait_for_selector(sel, state="visible", timeout=timeout)
            return sel
        except PWTimeout:
            continue
    raise ShootError(f"锚点未命中: {key} ({ANCHOR[key]})")


def _goto(page, url):
    """导航并等待网络空闲 + 字体就绪：杜绝在资源加载中途截图。"""
    resp = page.goto(url, wait_until="networkidle", timeout=20000)
    # 错误页守卫：HTTP 5xx 或页面内渲染出的错误视图都不允许截图
    if resp is not None and resp.status >= 500:
        raise ShootError(f"页面返回 {resp.status}: {url}")
    body = (page.text_content("body") or "")[:500]
    if "服务内部错误" in body or "页面不存在" in body:
        raise ShootError(f"页面渲染为错误视图: {url}")
    for _ in range(10):  # 字体加载最多再等 2s
        if page.evaluate(FONTS_OK_JS):
            return
        page.wait_for_timeout(200)


def _wait_imgs(page):
    for _ in range(12):  # 图片加载最多再等 3.6s
        if page.evaluate(IMG_OK_JS):
            return
        page.wait_for_timeout(300)
    if not page.evaluate(IMG_OK_JS):
        raise ShootError(f"页面存在未加载完成的图片: {page.url}")


def _wait_settle(page):
    """截图前收尾：严格等待全部元素渲染完成——DOM 变更归零、页面高度稳定、
    CSS 入场动画播完、回到页首、图片全部加载。"""
    try:
        page.evaluate(DOM_STABLE_JS)  # 等最后一次 DOM 变更后 400ms
    except Exception:
        pass  # 极端情况下脚本不可用则退化为固定等待
    for _ in range(6):  # 页面高度连续两次采样一致才视为布局稳定
        h1 = page.evaluate("document.documentElement.scrollHeight + '-' + document.body.scrollHeight")
        page.wait_for_timeout(200)
        h2 = page.evaluate("document.documentElement.scrollHeight + '-' + document.body.scrollHeight")
        if h1 == h2:
            break
    page.wait_for_timeout(350)  # 等 CSS 入场动画/过渡播完
    page.evaluate("window.scrollTo(0, 0)")
    _wait_imgs(page)


def _wait_ready(page, selector: str | None = None):
    page.wait_for_load_state("networkidle")
    if selector:
        page.wait_for_selector(selector, state="visible", timeout=8000)
    _wait_imgs(page)


def _login(page, base, bp):
    page.goto(f"{base}/login")
    _wait_ready(page, "#username")
    page.fill("#username", bp["login"]["username"])
    page.fill("#password", bp["login"]["password"])
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    if "/login" in page.url:
        raise ShootError("登录失败：提交后仍停留在登录页")


def _click_first(page, key: str):
    """点击锚点组中第一个命中的元素。"""
    for sel in ANCHOR[key]:
        el = page.query_selector(sel)
        if el:
            el.click()
            return
    raise ShootError(f"锚点未命中: {key}")


def _shoot_entry(page, base, entry: dict, out_dir: Path):
    route = entry["route"]
    action = entry["action"]

    if action == "login":
        _goto(page, f"{base}/login")
        _wait_anchor(page, "login")
        _wait_settle(page)
    elif action == "dashboard":
        _goto(page, base + "/")
        _wait_anchor(page, "dashboard")
        page.wait_for_selector(".chart-card", state="visible", timeout=8000)  # 图表容器（柱/横条变体均可）
        _wait_settle(page)
    elif action == "list":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        _wait_settle(page)
    elif action == "search":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        sample = None
        for sel in ("tbody tr td:nth-child(2)", ".row-card .rc-title"):  # 表格/卡片视图
            try:
                sample = page.eval_on_selector(sel, "el => el.textContent.trim()")
                if sample:
                    break
            except Exception:
                continue
        page.fill("#kw", sample)
        page.click(".search-bar button[type=submit]")
        page.wait_for_load_state("networkidle")  # 等检索结果（fetch）返回，避免截到旧表格/空表格
        _wait_anchor(page, "list")
        _wait_settle(page)
    elif action == "open_create":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        _click_first(page, "create")
        _wait_anchor(page, "edit_modal", timeout=5000)
        _wait_settle(page)
    elif action == "open_edit":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        _click_first(page, "edit")
        _wait_anchor(page, "edit_modal", timeout=5000)
        _wait_settle(page)
    elif action == "open_delete":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        _click_first(page, "delete")
        _wait_anchor(page, "del_modal", timeout=5000)
        _wait_settle(page)
    elif action == "open_detail":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        _click_first(page, "detail")
        _wait_anchor(page, "detail_pg")
        page.wait_for_timeout(600)  # 等详情图片渲染
        if not page.evaluate(IMG_OK_JS):
            raise ShootError("详情弹窗图片未加载完成")
        _wait_settle(page)
    elif action == "system_page":
        _goto(page, f"{base}{route}")
        _wait_settle(page)
    elif action == "export_toast":
        _goto(page, f"{base}{route}")
        _wait_anchor(page, "list")
        with page.expect_download(timeout=8000):
            _click_first(page, "export")
        _wait_settle(page)
    else:
        raise ShootError(f"未知 action: {action}")

    out = out_dir / entry["screenshot"]
    page.screenshot(path=str(out), full_page=True)  # 全页截图，避免长页面截断
    if not out.exists() or out.stat().st_size < 4096:
        raise ShootError(f"截图文件异常: {out}")


def shoot_all(bp: dict, manifest: list, port: int, out_dir: Path):
    """按 manifest 逐条截图；任何一条失败抛异常（整体失败，禁止带病继续）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    base = f"http://127.0.0.1:{port}"
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = ctx.new_page()
        try:
            _login(page, base, bp)
        except (ShootError, PWTimeout) as e:
            raise ShootError(f"登录阶段失败: {e}")

        for entry in manifest:
            last_err = None
            for attempt in (1, 2):  # 每个功能点失败自动重试一次（重新导航即恢复初始状态）
                try:
                    _shoot_entry(page, base, entry, out_dir)
                    last_err = None
                    break
                except (ShootError, PWTimeout) as e:
                    last_err = e
            if last_err is None:
                print(f"  [shot] {entry['screenshot']}")
            else:
                errors.append({"entry": entry["screenshot"],
                               "error": f"{last_err}（重试后仍失败）"})
        ctx.close()
        browser.close()

    if errors:
        raise ShootError("截图失败（整体终止，不产出文档）:\n" + json.dumps(errors, ensure_ascii=False, indent=2))
    return len(manifest)
