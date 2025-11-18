"""
主程序入口
启动浏览器，等待用户登录，然后保存登录状态
"""

import asyncio

from browser_cluster import BrowserCluster
from config import DEFAULT_LOGIN_URL, DEFAULT_LOGIN_WAIT_TIME, DEFAULT_SESSION_DIR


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
    login_url = DEFAULT_LOGIN_URL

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
        session_dir=DEFAULT_SESSION_DIR,  # session文件保存目录（默认"sessions"）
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

        # 等待指定时间让用户完成登录
        print("=" * 80)
        print("请在浏览器中完成登录操作...")
        print(f"等待 {DEFAULT_LOGIN_WAIT_TIME} 秒...")
        for i in range(DEFAULT_LOGIN_WAIT_TIME, 0, -1):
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


