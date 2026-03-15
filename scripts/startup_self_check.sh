#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"
TIMEOUT="${TIMEOUT:-8}"

PASS_COUNT=0
FAIL_COUNT=0

ok() {
  PASS_COUNT=$((PASS_COUNT + 1))
  echo "[OK]  $1"
}

fail() {
  FAIL_COUNT=$((FAIL_COUNT + 1))
  echo "[FAIL] $1"
}

section() {
  echo
  echo "==== $1 ===="
}

http_status() {
  local url="$1"
  curl -sS -m "$TIMEOUT" -o /tmp/mindparse_check_body.json -w "%{http_code}" "$url" || echo "000"
}

fetch_json() {
  local url="$1"
  curl -sS -m "$TIMEOUT" "$url"
}

json_field() {
  local key="$1"
  python3 -c 'import json,sys
key = sys.argv[1]
raw = sys.stdin.read().strip()
if not raw:
  print("")
  raise SystemExit(0)
obj = json.loads(raw)
value = obj.get(key, "")
if isinstance(value, (dict, list)):
  print(json.dumps(value, ensure_ascii=False))
else:
  print(value)
' "$key"
}

json_bool_path() {
  local path_expr="$1"
  python3 -c 'import json,sys
raw = sys.stdin.read().strip()
obj = json.loads(raw) if raw else {}
path = sys.argv[1].split(".")
cur = obj
for p in path:
  if isinstance(cur, dict):
    cur = cur.get(p)
  else:
    cur = None
    break
print(bool(cur))
' "$path_expr"
}

section "基础连通检查"
health_code="$(http_status "$BASE_URL/health")"
if [[ "$health_code" == "200" ]]; then
  ok "${BASE_URL}/health 可访问 (200)"
else
  fail "${BASE_URL}/health 不可访问，状态码: ${health_code}"
fi

section "路由完整性检查"
openapi_json="$(fetch_json "$BASE_URL/openapi.json" 2>/dev/null || true)"
if [[ -n "$openapi_json" ]]; then
  if grep -q '"/health/config"' <<< "$openapi_json"; then
    ok "存在 /health/config 路由"
  else
    fail "缺少 /health/config 路由（可能是旧版本进程）"
  fi

  if grep -q '"/health/embeddings"' <<< "$openapi_json"; then
    ok "存在 /health/embeddings 路由"
  else
    fail "缺少 /health/embeddings 路由（可能是旧版本进程）"
  fi
else
  fail "无法读取 openapi.json"
fi

section "配置诊断检查"
config_json="$(fetch_json "$BASE_URL/health/config" 2>/dev/null || true)"
if [[ -n "$config_json" ]]; then
  cfg_status="$(printf "%s" "$config_json" | json_field status 2>/dev/null || true)"
  if [[ "$cfg_status" == "ok" ]]; then
    ok "health/config 返回 status=ok"
  else
    fail "health/config 未返回 status=ok"
  fi

  sf_key_present="$(printf "%s" "$config_json" | json_bool_path config.siliconflow_api_key.present 2>/dev/null || true)"
  if [[ "$sf_key_present" == "True" ]]; then
    ok "检测到 siliconflow_api_key 已读取"
  else
    fail "未检测到 siliconflow_api_key（请检查 .env 和重启）"
  fi
else
  fail "无法访问 /health/config"
fi

section "Embeddings 连通性检查"
emb_json="$(fetch_json "$BASE_URL/health/embeddings" 2>/dev/null || true)"
if [[ -n "$emb_json" ]]; then
  emb_status="$(printf "%s" "$emb_json" | json_field status 2>/dev/null || true)"
  emb_stage="$(printf "%s" "$emb_json" | json_field stage 2>/dev/null || true)"
  if [[ "$emb_status" == "ok" && "$emb_stage" == "embeddings" ]]; then
    ok "embeddings 调用成功"
  else
    fail "embeddings 检查失败: $(printf "%s" "$emb_json" | tr '\n' ' ')"
  fi
else
  fail "无法访问 /health/embeddings"
fi

section "结果汇总"
echo "通过项: ${PASS_COUNT}"
echo "失败项: ${FAIL_COUNT}"

if [[ "$FAIL_COUNT" -gt 0 ]]; then
  echo "自检未通过。请先修复失败项后再上传 PDF。"
  exit 1
fi

echo "自检通过，可以开始上传和问答。"
