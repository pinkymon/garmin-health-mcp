#!/bin/bash
# ──────────────────────────────────────────
# Garmin Health MCP Server 設定腳本
# ──────────────────────────────────────────

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "📍 專案目錄: $PROJECT_DIR"

# 1. 設定 Garmin 帳號
echo ""
echo "🔐 請輸入你的 Garmin Connect 帳號資訊"
echo "   （資料只存在本地環境變數，不會上傳）"
echo ""
read -p "Garmin Email: " GARMIN_EMAIL
read -s -p "Garmin Password: " GARMIN_PASSWORD
echo ""

# 是否為中國版 Garmin Connect
read -p "是否使用中國版 Garmin Connect? (y/N): " IS_CN
if [[ "$IS_CN" == "y" || "$IS_CN" == "Y" ]]; then
    GARMIN_CN="true"
else
    GARMIN_CN="false"
fi

# 2. 建立 .env 檔案
cat > "$PROJECT_DIR/.env" << EOF
GARMIN_EMAIL=${GARMIN_EMAIL}
GARMIN_PASSWORD=${GARMIN_PASSWORD}
GARMIN_CN=${GARMIN_CN}
EOF

chmod 600 "$PROJECT_DIR/.env"
echo "✅ .env 檔案已建立"

# 3. 建立 .gitignore
cat > "$PROJECT_DIR/.gitignore" << 'EOF'
.env
.garmin_tokens/
garmin_health.db
.venv/
__pycache__/
*.pyc
EOF
echo "✅ .gitignore 已建立"

# 4. 測試連線
echo ""
echo "🔄 測試 Garmin Connect 連線..."
source "$PROJECT_DIR/.venv/bin/activate"
export GARMIN_EMAIL GARMIN_PASSWORD GARMIN_CN

python3 -c "
from sync import get_garmin_client
client = get_garmin_client()
name = client.get_full_name()
print(f'✅ 連線成功！使用者: {name}')
"

echo ""
echo "🎉 設定完成！"
echo ""
echo "接下來請將以下 MCP 設定加入 Claude Code："
echo ""
echo "  在 .claude/settings.json 的 mcpServers 加入："
echo ""
echo "  \"garmin-health\": {"
echo "    \"command\": \"$PROJECT_DIR/.venv/bin/python\","
echo "    \"args\": [\"$PROJECT_DIR/server.py\"],"
echo "    \"env\": {"
echo "      \"GARMIN_EMAIL\": \"${GARMIN_EMAIL}\","
echo "      \"GARMIN_PASSWORD\": \"***\","
echo "      \"GARMIN_CN\": \"${GARMIN_CN}\""
echo "    }"
echo "  }"
echo ""
