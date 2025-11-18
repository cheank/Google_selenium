"""
浏览器控制器模块
负责单个浏览器的启动、关闭、页面操作和接口监听
"""

import json
import time
from typing import Callable, Optional, List, Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.remote.webdriver import WebDriver

from config import (
    DEFAULT_GRAPHQL_URL,
    DEFAULT_BROWSER_ID,
    DEFAULT_BROWSER_NAME,
    DEFAULT_SESSION_DIR,
    CHROME_PERFORMANCE_ARGS,
    CHROME_PREFS,
    CHROME_EXPERIMENTAL_OPTIONS,
    CHROME_USER_AGENT,
    STEALTH_JS_SNIPPET,
    LISTEN_POLL_INTERVAL,
)
from session_manager import SessionManager


class BrowserController:
    """
    单个浏览器控制类
    - 负责启动/关闭浏览器
    - 打开指定页面
    - 监听并过滤 GraphQL 请求
    - 管理登录状态（通过 SessionManager）
    """

    def __init__(
        self,
        graphql_url: str = DEFAULT_GRAPHQL_URL,
        driver_path: Optional[str] = None,
        headless: bool = False,
        on_match: Optional[Callable] = None,
        browser_id: int = DEFAULT_BROWSER_ID,
        browser_name: str = DEFAULT_BROWSER_NAME,
        session_dir: str = DEFAULT_SESSION_DIR,
    ) -> None:
        """
        :param graphql_url: 需要监听的接口前缀
        :param driver_path: chromedriver 路径，None 时走默认查找
        :param headless: 是否使用无头模式
        :param on_match: 当捕获到匹配请求时的回调函数 (request) -> None
        :param browser_id: 浏览器ID，用于生成保存文件名（默认1）
        :param browser_name: 浏览器名称，用于生成保存文件名（默认"default"）
        :param session_dir: 保存session文件的目录（默认"sessions"）
        """
        self.graphql_url = graphql_url
        self.driver: Optional[WebDriver] = None
        self.driver_path = driver_path
        self.headless = headless
        self.on_match = on_match
        self.browser_id = browser_id
        self.browser_name = browser_name
        self.session_dir = session_dir

        # 初始化 SessionManager
        self.session_manager = SessionManager(
            browser_id=browser_id,
            browser_name=browser_name,
            session_dir=session_dir,
        )
        self._session_loaded = False  # 标记 session 是否已加载

    def _setup_chrome_options(self) -> Options:
        """设置 Chrome 选项，优化性能"""
        chrome_options = Options()

        # 是否无头
        if self.headless:
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--disable-gpu")

        # 添加性能优化参数
        for arg in CHROME_PERFORMANCE_ARGS:
            chrome_options.add_argument(arg)

        # 设置自定义 User-Agent（如配置）
        if CHROME_USER_AGENT:
            chrome_options.add_argument(f"--user-agent={CHROME_USER_AGENT}")

        # 设置首选项
        chrome_options.add_experimental_option("prefs", CHROME_PREFS)

        # 设置实验性选项
        chrome_options.add_experimental_option(
            "excludeSwitches", CHROME_EXPERIMENTAL_OPTIONS["excludeSwitches"]
        )
        chrome_options.add_experimental_option(
            "useAutomationExtension", CHROME_EXPERIMENTAL_OPTIONS["useAutomationExtension"]
        )

        # 开启性能日志，用于捕获 Network 相关事件
        chrome_options.set_capability(
            "goog:loggingPrefs",
            {"performance": "ALL"},
        )

        return chrome_options

    def start(self) -> None:
        """启动浏览器（优化性能，快速启动）"""
        chrome_options = self._setup_chrome_options()

        # 创建 ChromeDriver
        service = Service(self.driver_path) if self.driver_path else Service()
        self.driver = webdriver.Chrome(service=service, options=chrome_options)

        if STEALTH_JS_SNIPPET:
            try:
                self.driver.execute_cdp_cmd(
                    "Page.addScriptToEvaluateOnNewDocument",
                    {"source": STEALTH_JS_SNIPPET},
                )
            except Exception as e:
                print(f"[{self.browser_id}_{self.browser_name}] 注入隐身脚本失败: {e}")

        # 设置 SessionManager 的 driver
        self.session_manager.set_driver(self.driver)

        # 延迟加载 session，在首次访问页面时再加载（加快启动速度）

    def stop(self) -> None:
        """关闭浏览器，并保存登录状态"""
        if self.driver:
            # 保存登录状态
            self.session_manager.save_session()
            self.driver.quit()
            self.driver = None
            self._session_loaded = False

    def open_url(self, url: str) -> None:
        """打开指定 URL，首次访问时自动加载 session"""
        if not self.driver:
            raise RuntimeError("浏览器尚未启动，请先调用 start()")

        # 首次访问时，延迟加载 session（加快启动速度）
        if not self._session_loaded:
            if self.session_manager.load_session():
                self._session_loaded = True

        self.driver.get(url)

    def listen_graphql(self, timeout: int = 30) -> List[Any]:
        """
        监听指定时间内的 graphql 接口请求

        使用 Chrome DevTools 性能日志，而不是 selenium-wire，
        启动更快，占用资源更少。

        :param timeout: 监听秒数
        :return: 捕获到的所有 graphql 响应体列表（原始字符串或 JSON）
        """
        if not self.driver:
            raise RuntimeError("浏览器尚未启动，请先调用 start()")

        # 延迟开启 Network 域，只在需要监听时开启（加快启动速度）
        try:
            self.driver.execute_cdp_cmd("Network.enable", {})
        except Exception:
            # 某些版本可能不支持，忽略错误
            pass

        start_time = time.time()
        print(f"开始监听 {self.graphql_url}，时长 {timeout} 秒...")

        # 为了避免重复打印，记录已经处理过的 requestId
        handled_ids = set()
        results = []

        while time.time() - start_time < timeout:
            # 读取 Performance 日志
            for entry in self.driver.get_log("performance"):
                try:
                    message = json.loads(entry["message"])
                    msg = message.get("message", {})
                    method = msg.get("method")
                    params = msg.get("params", {})
                except Exception:
                    continue

                # 请求发起事件：打印请求信息
                if method == "Network.requestWillBeSent":
                    request = params.get("request", {})
                    url = request.get("url", "")

                    if not url.startswith(self.graphql_url):
                        continue

                    method_req = request.get("method")
                    post_data = request.get("postData")

                    print("=" * 80)
                    print(f"[捕获请求] {method_req} {url}")
                    if post_data:
                        print(f"请求体: {post_data}")

                # 响应事件：获取返回值
                if method == "Network.responseReceived":
                    response = params.get("response", {})
                    url = response.get("url", "")
                    request_id = params.get("requestId")

                    if not url.startswith(self.graphql_url):
                        continue

                    if request_id in handled_ids:
                        continue
                    handled_ids.add(request_id)

                    body_text = None
                    try:
                        # 通过 CDP 获取响应体
                        body = self.driver.execute_cdp_cmd(
                            "Network.getResponseBody",
                            {"requestId": request_id},
                        )
                        body_text = body.get("body")
                    except Exception as e:
                        body_text = f"<获取响应体失败: {e}>"

                    print("-" * 80)
                    print(f"[捕获响应] {url}")
                    if body_text is not None:
                        print(f"响应体: {body_text}")

                    # 尝试解析为 JSON，方便后续使用
                    parsed = None
                    if body_text and body_text.startswith("{"):
                        try:
                            parsed = json.loads(body_text)
                        except Exception:
                            parsed = body_text
                    else:
                        parsed = body_text

                    results.append(parsed)

                    if self.on_match:
                        # 回调传 parsed 结果
                        self.on_match(parsed)

            time.sleep(LISTEN_POLL_INTERVAL)

        return results


