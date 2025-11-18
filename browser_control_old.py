from typing import List, Callable, Optional, Dict, Any
import time
import json
import asyncio
import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.remote.webdriver import WebDriver


class BrowserController:
    """
    单个浏览器控制类
    - 负责启动/关闭浏览器
    - 打开指定页面
    - 监听并过滤 https://www.kuaishou.com/graphql 请求
    """

    def __init__(
        self,
        graphql_url: str = "https://www.kuaishou.com/graphql",
        driver_path: Optional[str] = None,
        headless: bool = False,
        on_match: Optional[Callable] = None,
        browser_id: int = 1,
        browser_name: str = "default",
        session_dir: str = "sessions",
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
        self.session_file = os.path.join(
            session_dir, f"{browser_id}_{browser_name}.json"
        )
        self._session_loaded = False  # 标记 session 是否已加载

    def _get_local_storage(self) -> Dict[str, str]:
        """获取当前页面的 localStorage"""
        if not self.driver:
            return {}
        try:
            # 通过 JavaScript 获取所有 localStorage 项
            script = """
            var items = {};
            for (var i = 0; i < localStorage.length; i++) {
                var key = localStorage.key(i);
                items[key] = localStorage.getItem(key);
            }
            return items;
            """
            return self.driver.execute_script(script) or {}
        except Exception as e:
            print(f"获取 localStorage 失败: {e}")
            return {}

    def _set_local_storage(self, items: Dict[str, str]) -> None:
        """设置当前页面的 localStorage"""
        if not self.driver or not items:
            return
        try:
            # 通过 JavaScript 设置所有 localStorage 项
            script = """
            var items = arguments[0];
            for (var key in items) {
                localStorage.setItem(key, items[key]);
            }
            """
            self.driver.execute_script(script, items)
        except Exception as e:
            print(f"设置 localStorage 失败: {e}")

    def save_session(self) -> None:
        """
        保存当前浏览器的登录状态（cookies 和 localStorage）到文件
        在关闭浏览器前调用，确保完整保存登录信息
        """
        if not self.driver:
            print(f"[{self.browser_id}_{self.browser_name}] 浏览器未启动，跳过保存")
            return

        try:
            print(f"[{self.browser_id}_{self.browser_name}] 开始保存登录状态...")
            
            # 确保目录存在
            os.makedirs(self.session_dir, exist_ok=True)

            # 获取 cookies（所有域名的 cookies）
            cookies = self.driver.get_cookies()
            print(f"[{self.browser_id}_{self.browser_name}] 获取到 {len(cookies)} 个 cookies")

            # 获取 localStorage（需要访问目标域名）
            localStorage = {}
            current_url = self.driver.current_url
            
            # 如果当前不在目标域名，尝试访问以获取 localStorage
            if not current_url or "kuaishou.com" not in current_url:
                try:
                    print(f"[{self.browser_id}_{self.browser_name}] 访问 kuaishou.com 以获取 localStorage...")
                    self.driver.get("https://www.kuaishou.com")
                    time.sleep(0.3)  # 减少等待时间
                except Exception as e:
                    print(f"[{self.browser_id}_{self.browser_name}] 访问域名失败: {e}")
            
            # 尝试获取 localStorage
            try:
                localStorage = self._get_local_storage()
                print(f"[{self.browser_id}_{self.browser_name}] 获取到 {len(localStorage)} 个 localStorage 项")
            except Exception as e:
                print(f"[{self.browser_id}_{self.browser_name}] 获取 localStorage 失败: {e}")

            # 保存到文件
            session_data = {
                "cookies": cookies,
                "localStorage": localStorage,
                "browser_id": self.browser_id,
                "browser_name": self.browser_name,
                "saved_at": time.time(),
            }

            with open(self.session_file, "w", encoding="utf-8") as f:
                json.dump(session_data, f, ensure_ascii=False, indent=2)

            print(f"[{self.browser_id}_{self.browser_name}] ✓ 登录状态已保存到: {self.session_file}")
        except Exception as e:
            print(f"[{self.browser_id}_{self.browser_name}] ✗ 保存登录状态失败: {e}")

    def load_session(self) -> bool:
        """
        从文件加载登录状态（cookies 和 localStorage）
        在启动浏览器后调用，恢复上次保存的登录状态
        
        :return: 是否成功加载
        """
        if not self.driver:
            print(f"[{self.browser_id}_{self.browser_name}] 浏览器未启动，无法加载状态")
            return False
            
        if not os.path.exists(self.session_file):
            print(f"[{self.browser_id}_{self.browser_name}] 未找到保存的状态文件: {self.session_file}")
            return False

        try:
            print(f"[{self.browser_id}_{self.browser_name}] 开始加载登录状态...")
            
            with open(self.session_file, "r", encoding="utf-8") as f:
                session_data = json.load(f)

            cookies = session_data.get("cookies", [])
            localStorage = session_data.get("localStorage", {})

            if not cookies and not localStorage:
                print(f"[{self.browser_id}_{self.browser_name}] 状态文件为空，跳过加载")
                return False

            print(f"[{self.browser_id}_{self.browser_name}] 从文件读取到 {len(cookies)} 个 cookies, {len(localStorage)} 个 localStorage 项")

            # 先访问目标域名，才能设置 cookies
            if cookies:
                # 从第一个 cookie 获取域名
                domain = None
                for cookie in cookies:
                    if "domain" in cookie:
                        domain = cookie["domain"]
                        break

                if domain:
                    # 访问域名根路径
                    domain_clean = domain.lstrip('.')
                    # 默认使用 https
                    base_url = f"https://{domain_clean}"
                    
                    try:
                        print(f"[{self.browser_id}_{self.browser_name}] 访问 {base_url} 以设置 cookies...")
                        self.driver.get(base_url)
                        time.sleep(0.3)  # 减少等待时间，加快启动
                    except Exception as e:
                        print(f"[{self.browser_id}_{self.browser_name}] 访问域名失败: {e}")

                # 设置 cookies
                success_count = 0
                for cookie in cookies:
                    try:
                        # 移除可能导致问题的字段
                        cookie_to_set = {k: v for k, v in cookie.items() if k in ["name", "value", "domain", "path", "expiry", "secure", "httpOnly", "sameSite"]}
                        if "expiry" in cookie_to_set:
                            # 确保 expiry 是整数
                            try:
                                cookie_to_set["expiry"] = int(cookie_to_set["expiry"])
                            except (ValueError, TypeError):
                                # 如果 expiry 无效，移除它
                                cookie_to_set.pop("expiry", None)
                        self.driver.add_cookie(cookie_to_set)
                        success_count += 1
                    except Exception as e:
                        print(f"[{self.browser_id}_{self.browser_name}] 设置 cookie {cookie.get('name', 'unknown')} 失败: {e}")
                
                print(f"[{self.browser_id}_{self.browser_name}] 成功设置 {success_count}/{len(cookies)} 个 cookies")

            # 设置 localStorage（需要在目标页面）
            if localStorage:
                current_url = self.driver.current_url
                if current_url and ("kuaishou.com" in current_url or current_url.startswith("http")):
                    try:
                        self._set_local_storage(localStorage)
                        print(f"[{self.browser_id}_{self.browser_name}] 成功设置 {len(localStorage)} 个 localStorage 项")
                    except Exception as e:
                        print(f"[{self.browser_id}_{self.browser_name}] 设置 localStorage 失败: {e}")
                else:
                    print(f"[{self.browser_id}_{self.browser_name}] 当前不在目标域名，跳过设置 localStorage")

            print(f"[{self.browser_id}_{self.browser_name}] ✓ 登录状态已加载从: {self.session_file}")
            self._session_loaded = True
            return True
        except Exception as e:
            print(f"[{self.browser_id}_{self.browser_name}] ✗ 加载登录状态失败: {e}")
            return False

    def start(self) -> None:
        """启动浏览器（优化性能，快速启动）"""
        chrome_options = Options()

        # 是否无头
        if self.headless:
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--disable-gpu")

        # 性能优化参数 - 加快启动速度
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--disable-infobars")
        chrome_options.add_argument("--disable-popup-blocking")
        chrome_options.add_argument("--disable-notifications")
        
        # 更多性能优化参数
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--disable-features=IsolateOrigins,site-per-process")
        chrome_options.add_argument("--disable-web-security")
        chrome_options.add_argument("--disable-features=VizDisplayCompositor")
        chrome_options.add_argument("--disable-background-timer-throttling")
        chrome_options.add_argument("--disable-backgrounding-occluded-windows")
        chrome_options.add_argument("--disable-renderer-backgrounding")
        chrome_options.add_argument("--disable-ipc-flooding-protection")
        chrome_options.add_argument("--disable-hang-monitor")
        chrome_options.add_argument("--disable-client-side-phishing-detection")
        chrome_options.add_argument("--disable-component-update")
        chrome_options.add_argument("--disable-default-apps")
        chrome_options.add_argument("--disable-sync")
        chrome_options.add_argument("--no-first-run")
        chrome_options.add_argument("--no-default-browser-check")
        chrome_options.add_argument("--disable-translate")
        chrome_options.add_argument("--disable-background-networking")
        chrome_options.add_argument("--disable-breakpad")
        chrome_options.add_argument("--disable-component-extensions-with-background-pages")
        chrome_options.add_argument("--disable-domain-reliability")
        chrome_options.add_argument("--disable-features=TranslateUI")
        chrome_options.add_argument("--disable-prompt-on-repost")
        chrome_options.add_argument("--disable-session-crashed-bubble")
        chrome_options.add_argument("--disable-software-rasterizer")
        chrome_options.add_argument("--disable-speech-api")
        chrome_options.add_argument("--hide-scrollbars")
        chrome_options.add_argument("--mute-audio")
        chrome_options.add_argument("--no-pings")
        chrome_options.add_argument("--use-fake-ui-for-media-stream")
        chrome_options.add_argument("--use-fake-device-for-media-stream")

        # 关闭图片、CSS、字体等资源加载，大幅加快启动和页面加载
        prefs = {
            "profile.managed_default_content_settings.images": 2,  # 禁用图片
            "profile.default_content_setting_values.notifications": 2,
            "profile.default_content_settings.popups": 0,
            "profile.managed_default_content_settings.stylesheets": 2,  # 禁用CSS
            "profile.managed_default_content_settings.plugins": 2,  # 禁用插件
            "profile.managed_default_content_settings.media_stream": 2,  # 禁用媒体流
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        # 禁用自动化提示
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        chrome_options.add_experimental_option("useAutomationExtension", False)

        # 开启性能日志，用于捕获 Network 相关事件
        chrome_options.set_capability(
            "goog:loggingPrefs",
            {"performance": "ALL"},
        )

        # 创建 ChromeDriver
        service = Service(self.driver_path) if self.driver_path else Service()
        self.driver = webdriver.Chrome(service=service, options=chrome_options)

        # 开启 Network 域，用于后续通过 CDP 获取响应体（延迟到需要时再开启）
        # 注释掉，在 listen_graphql 时再开启，加快启动速度
        # try:
        #     self.driver.execute_cdp_cmd("Network.enable", {})
        # except Exception:
        #     pass

        # 延迟加载 session，在首次访问页面时再加载（加快启动速度）
        # self.load_session()  # 移到 open_url 或首次访问时

    def stop(self) -> None:
        """关闭浏览器，并保存登录状态"""
        if self.driver:
            # 保存登录状态
            self.save_session()
            self.driver.quit()
            self.driver = None

    def open_url(self, url: str) -> None:
        """打开指定 URL，首次访问时自动加载 session"""
        if not self.driver:
            raise RuntimeError("浏览器尚未启动，请先调用 start()")
        
        # 首次访问时，延迟加载 session（加快启动速度）
        if not self._session_loaded:
            self.load_session()
        
        self.driver.get(url)

    def listen_graphql(self, timeout: int = 30):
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
                    request_id = params.get("requestId")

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

            time.sleep(0.2)  # 减少轮询间隔，提高响应速度

        return results


class BrowserCluster:
    """
    浏览器控制集群类
    - 管理多个 BrowserController 实例
    - 支持批量启动/关闭/打开页面/监听
    """

    def __init__(
        self,
        size: int = 1,
        browser_name: str = "default",
        browser_id_start: int = 1,
        **browser_kwargs
    ) -> None:
        """
        :param size: 浏览器实例数量
        :param browser_name: 浏览器名称（所有实例共享，或通过 browser_names 列表指定）
        :param browser_id_start: 浏览器ID起始值（默认1，每个实例ID递增）
        :param browser_kwargs: 传递给 BrowserController 的其他参数（如 headless 等）
        """
        # 如果 browser_kwargs 中有 browser_name，使用它；否则使用参数
        browser_kwargs.setdefault("browser_name", browser_name)
        
        self.controllers: List[BrowserController] = []
        for i in range(size):
            kwargs = browser_kwargs.copy()
            kwargs["browser_id"] = browser_id_start + i
            # 如果提供了 browser_names 列表，使用对应的名称
            if "browser_names" in kwargs:
                browser_names = kwargs.pop("browser_names")
                if isinstance(browser_names, list) and i < len(browser_names):
                    kwargs["browser_name"] = browser_names[i]
            self.controllers.append(BrowserController(**kwargs))

    def start_all(self) -> None:
        """启动所有浏览器"""
        for idx, controller in enumerate(self.controllers, start=1):
            print(f"启动第 {idx} 个浏览器...")
            controller.start()

    def stop_all(self) -> None:
        """关闭所有浏览器"""
        for idx, controller in enumerate(self.controllers, start=1):
            print(f"关闭第 {idx} 个浏览器...")
            controller.stop()

    def open_all(self, url: str) -> None:
        """所有浏览器都打开同一个 URL"""
        for idx, controller in enumerate(self.controllers, start=1):
            print(f"第 {idx} 个浏览器打开: {url}")
            controller.open_url(url)

    def listen_all(self, timeout: int = 30):
        """
        所有浏览器同时监听 graphql 请求
        （简单串行调用，可根据需求改为多线程）
        """
        all_results = []
        for idx, controller in enumerate(self.controllers, start=1):
            print(f"第 {idx} 个浏览器开始监听...")
            res = controller.listen_graphql(timeout=timeout)
            all_results.append(res)
        return all_results


async def main_async() -> None:
    """
    启动浏览器，等待用户登录，然后保存登录状态
    
    工作流程：
    1. 启动浏览器
    2. 打开快手首页（或让用户手动打开）
    3. 等待30秒让用户完成登录
    4. 保存浏览器登录状态到 sessions/1_default.json
    5. 关闭浏览器
    """
    # 登录页面URL（快手首页）
    login_url = "https://www.kuaishou.com"
    
    # 搜索页面URL（不使用时已注释）
    # search_url = (
    #     "https://www.kuaishou.com/search/video?"
    #     "searchKey=%E7%BE%8E%E5%A5%B3cos"
    # )

    cluster = BrowserCluster(
        size=1,
        browser_name="default",  # 浏览器名称（默认"default"）
        browser_id_start=1,  # 浏览器ID起始值（默认1）
        headless=False,  # 如需后台运行改为 True
        session_dir="sessions",  # session文件保存目录（默认"sessions"）
    )

    try:
        # 启动浏览器
        print("=" * 80)
        print("启动浏览器...")
        cluster.start_all()
        
        # 打开登录页面
        print("=" * 80)
        print(f"打开登录页面: {login_url}")
        cluster.open_all(login_url)
        
        # 等待30秒让用户完成登录
        print("=" * 80)
        print("请在浏览器中完成登录操作...")
        print("等待30秒...")
        for i in range(30, 0, -1):
            print(f"剩余时间: {i} 秒", end="\r")
            await asyncio.sleep(1)
        print("\n" + "=" * 80)
        
        # 保存浏览器登录状态
        print("正在保存登录状态...")
        # stop_all() 会自动保存登录状态
        cluster.stop_all()
        
        print("=" * 80)
        print("✓ 登录状态已保存完成！")
        print("下次运行程序时会自动加载已保存的登录状态。")
        print("=" * 80)
        
        # ========== 以下代码为监听接口功能，当前不使用，已注释 ==========
        # # 先异步启动监听，返回值为所有 graphql 响应
        # listen_task = asyncio.create_task(
        #     asyncio.to_thread(cluster.listen_all, 60)
        # )
        # # 确保监听已进入循环
        # await asyncio.sleep(2)
        # # 再打开目标链接，触发 graphql 请求
        # cluster.open_all(search_url)
        # # 等待监听完成，并拿到所有返回值
        # all_results = await listen_task
        # print("=== 收集到的 graphql 返回值数量 ===")
        # print(len(all_results))
        # ========== 监听接口功能结束 ==========
        
    except KeyboardInterrupt:
        print("\n用户中断，正在保存登录状态...")
        cluster.stop_all()
    except Exception as e:
        print(f"发生错误: {e}")
        print("正在保存登录状态...")
        cluster.stop_all()


if __name__ == "__main__":
    asyncio.run(main_async())


