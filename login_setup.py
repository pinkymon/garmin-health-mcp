"""
互動式 Garmin 登入設定（支援 MFA 一次性代碼）
"""

import os
import getpass
from pathlib import Path

from garminconnect import Garmin

TOKEN_DIR = Path(__file__).parent / ".garmin_tokens"
ENV_FILE = Path(__file__).parent / ".env"


def prompt_mfa():
    """MFA callback - Garmin 需要驗證碼時會自動呼叫這個函式"""
    print("\n📱 Garmin 需要一次性驗證碼 (MFA)")
    print("   請查看你的 Email 或 Garmin Connect App")
    code = input("\n請輸入一次性代碼: ").strip()
    return code


def main():
    print("🔐 Garmin Connect 登入設定")
    print("=" * 40)

    email = input("Garmin Email: ").strip()
    password = getpass.getpass("Garmin Password: ")

    is_cn_input = input("是否使用中國版 Garmin Connect? (y/N): ").strip().lower()
    is_cn = is_cn_input in ("y", "yes")

    print("\n🔄 嘗試登入 Garmin Connect...")

    # prompt_mfa 是關鍵！Garmin 會在需要 MFA 時自動呼叫它
    client = Garmin(
        email=email,
        password=password,
        is_cn=is_cn,
        prompt_mfa=prompt_mfa,
    )

    # 傳入 tokenstore 路徑，login 成功後會自動儲存 token
    TOKEN_DIR.mkdir(exist_ok=True)
    token_file = TOKEN_DIR / "garmin_tokens.json"

    try:
        client.login(str(token_file))
        print("✅ 登入成功！")
        print(f"💾 Token 已儲存到 {token_file}")
    except Exception as e:
        print(f"❌ 登入失敗: {e}")
        return

    # 測試 API
    try:
        name = client.get_full_name()
        print(f"👤 使用者: {name}")
    except Exception:
        print("👤 登入成功（無法取得使用者名稱）")

    # 儲存 .env
    with open(ENV_FILE, "w") as f:
        f.write(f"GARMIN_EMAIL={email}\n")
        f.write(f"GARMIN_PASSWORD={password}\n")
        f.write(f"GARMIN_CN={'true' if is_cn else 'false'}\n")
    os.chmod(ENV_FILE, 0o600)
    print(f"📄 .env 已儲存（權限 600）")

    print("\n🎉 設定完成！可以回去告訴 Claude 了")


if __name__ == "__main__":
    main()
