import requests
import json
import os

from pypushdeer import PushDeer

if __name__ == '__main__':
    sckey = os.environ.get("SENDKEY", "")

    title = ""
    success, fail, repeats = 0, 0, 0
    context = ""

    # 修正1: 默认值必须是字符串，否则 [].split("&") 会抛 AttributeError
    # 同时过滤空串，避免 COOKIES 末尾多一个 & 时多跑一次空 cookie
    cookies = [c for c in os.environ.get("COOKIES", "").split("&") if c.strip()]

    if cookies:
        check_in_url = "https://glados.cloud/api/user/checkin"
        status_url = "https://glados.cloud/api/user/status"
        referer = 'https://glados.cloud/console/checkin'
        origin = "https://glados.cloud"
        useragent = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                     "AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/102.0.0.0 Safari/537.36")
        payload = {'token': 'glados.cloud'}

        for idx, cookie in enumerate(cookies, 1):
            email = ""
            points = 0
            message_days = "error"

            # 修正2: 网络请求整体 try，避免单个账号网络抖动直接让整个 job 失败
            try:
                checkin = requests.post(
                    check_in_url,
                    headers={
                        'cookie': cookie, 'referer': referer, 'origin': origin,
                        'user-agent': useragent,
                        'content-type': 'application/json;charset=UTF-8'
                    },
                    data=json.dumps(payload),
                    timeout=30,
                )
                state = requests.get(
                    status_url,
                    headers={
                        'cookie': cookie, 'referer': referer,
                        'origin': origin, 'user-agent': useragent
                    },
                    timeout=30,
                )
            except requests.RequestException as e:
                fail += 1
                context += f"账号#{idx}: 请求异常({e}), P: 0, 剩余: error | "
                print(f"[{idx}] Request exception: {e}")
                continue

            # ---- 解析签到结果 ----
            try:
                check_json = checkin.json()
            except ValueError:
                check_json = {}

            if checkin.status_code == 200 and isinstance(check_json, dict):
                # 修正3: message 可能为 None，不能直接做 in 判断
                check_result = check_json.get('message') or ""
                points = check_json.get('points') or 0

                if "Checkin! Got" in check_result:
                    success += 1
                elif "Checkin Repeats!" in check_result:
                    repeats += 1
                else:
                    fail += 1
                    print(f"[{idx}] 签到返回异常: {check_result!r}")
            else:
                fail += 1
                # 打印状态码和前 200 字符，方便排查 cookie 失效 / 接口变更
                print(f"[{idx}] checkin 状态码={checkin.status_code}, "
                      f"body={checkin.text[:200]!r}")

            # ---- 解析账号状态 (这里就是原来 KeyError: 'data' 的出处) ----
            try:
                state_json = state.json()
            except ValueError:
                state_json = {}

            # 修正4: 逐层安全取值，data 可能不存在 / 为 None / 非 dict
            data = state_json.get('data') if isinstance(state_json, dict) else None
            if isinstance(data, dict):
                email = data.get('email') or ""
                raw_leftdays = data.get('leftDays')
                try:
                    leftdays = int(float(raw_leftdays))
                    message_days = f"{leftdays} 天"
                except (TypeError, ValueError):
                    # leftDays 可能是 "0"、None、空串、非数字字符串
                    message_days = "error"
                    print(f"[{idx}] leftDays 解析失败: {raw_leftdays!r}")
            else:
                # 到这里说明 status 接口没按预期返回，多半是 cookie 失效
                print(f"[{idx}] status 返回异常: 状态码={state.status_code}, "
                      f"body={state.text[:200]!r}")

            context += f"账号: {email}, P: {points}, 剩余: {message_days} | "

        title = f'Glados, 成功{success},失败{fail},重复{repeats}'
        print("Send Content:\n" + context)
    else:
        title = '# 未找到 cookies!'

    print("sckey:", sckey)
    print("cookies:", cookies)

    if not sckey:
        print("Not push")
    else:
        pushdeer = PushDeer(pushkey=sckey)
        pushdeer.send_text(title, desp=context)
