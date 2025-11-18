"""
浏览器集群模块
管理多个浏览器实例，支持批量操作
"""

from typing import List

from browser_controller import BrowserController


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

        :param timeout: 监听时长（秒）
        :return: 所有浏览器的监听结果列表
        """
        all_results = []
        for idx, controller in enumerate(self.controllers, start=1):
            print(f"第 {idx} 个浏览器开始监听...")
            res = controller.listen_graphql(timeout=timeout)
            all_results.append(res)
        return all_results


