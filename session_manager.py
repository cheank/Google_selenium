"""
Session 管理模块
负责浏览器登录状态的保存和加载
"""

import os
import json
import time
from typing import Dict, Optional
from selenium.webdriver.remote.webdriver import WebDriver

from config import SESSION_LOAD_WAIT_TIME


class SessionManager:
    """Session 管理器，负责保存和加载浏览器登录状态"""

    def __init__(
        self,
        browser_id: int,
        browser_name: str,
        session_dir: str = "sessions",
        driver: Optional[WebDriver] = None,
    ):
        """
        :param browser_id: 浏览器ID
        :param browser_name: 浏览器名称
        :param session_dir: session文件保存目录
        :param driver: WebDriver 实例
        """
        self.browser_id = browser_id
        self.browser_name = browser_name
        self.session_dir = session_dir
        self.driver = driver
        self.session_file = os.path.join(
            session_dir, f"{browser_id}_{browser_name}.json"
        )

    def set_driver(self, driver: WebDriver) -> None:
        """设置 WebDriver 实例"""
        self.driver = driver

    def _get_local_storage(self) -> Dict[str, str]:
        """获取当前页面的 localStorage"""
        if not self.driver:
            return {}
        try:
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
            print(f"[{self.browser_id}_{self.browser_name}] 获取 localStorage 失败: {e}")
            return {}

    def _set_local_storage(self, items: Dict[str, str]) -> None:
        """设置当前页面的 localStorage"""
        if not self.driver or not items:
            return
        try:
            script = """
            var items = arguments[0];
            for (var key in items) {
                localStorage.setItem(key, items[key]);
            }
            """
            self.driver.execute_script(script, items)
        except Exception as e:
            print(f"[{self.browser_id}_{self.browser_name}] 设置 localStorage 失败: {e}")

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
                    time.sleep(SESSION_LOAD_WAIT_TIME)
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
                    base_url = f"https://{domain_clean}"

                    try:
                        print(f"[{self.browser_id}_{self.browser_name}] 访问 {base_url} 以设置 cookies...")
                        self.driver.get(base_url)
                        time.sleep(SESSION_LOAD_WAIT_TIME)
                    except Exception as e:
                        print(f"[{self.browser_id}_{self.browser_name}] 访问域名失败: {e}")

                # 设置 cookies
                success_count = 0
                for cookie in cookies:
                    try:
                        # 移除可能导致问题的字段
                        cookie_to_set = {
                            k: v
                            for k, v in cookie.items()
                            if k in ["name", "value", "domain", "path", "expiry", "secure", "httpOnly", "sameSite"]
                        }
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
            return True
        except Exception as e:
            print(f"[{self.browser_id}_{self.browser_name}] ✗ 加载登录状态失败: {e}")
            return False


