# Deployment Information — CP6

## Trạng thái

Agent Part 6 và Redis đã chạy trên Railway. Đã kiểm tra **4/4 endpoint public** tại `2026-11-26T09:57:40.295244+00:00`.

**Bộ ảnh:** đã đủ `dashboard.png`, `running.png` và `test.png` trong `screenshots/`. Ảnh dashboard do người học cung cấp từ Downloads, hiển thị project Railway ở môi trường production với cả agent và Redis Online; đã kiểm tra trực quan và chép nguyên file vào repo.

## Public URL và nền tảng

- Base URL: `https://agent-production-49b4e6b2.up.railway.app`.
- [Health check](https://agent-production-49b4e6b2.up.railway.app/health), [Readiness](https://agent-production-49b4e6b2.up.railway.app/ready).
- Nền tảng chính: Railway, project `day14-production-agent`.
- [Project dashboard](https://railway.com/project/2f3faad2-01ba-47ce-996b-cbb3ffa77642).
- Service: `agent` + `Redis`, environment `production`.
- Deployment agent thành công: `8683509d-30a9-4ef4-9a02-b292118ab2ed`.
- Source: `06-lab-complete/`, upload code local bằng CLI; không dùng app mẫu trong `03-cloud-deployment/` và chưa cấu hình GitHub autodeploy.

Đây là API, chưa có trang chủ tại `/`; dùng `/health` để xem dịch vụ hoạt động trong trình duyệt.

## Kiến trúc

```mermaid
flowchart LR
    Client[Client] -->|HTTPS| Edge[Railway public domain]
    Edge -->|PORT 8000| Agent[Agent: 2 Uvicorn worker]
    Agent -->|REDIS_URL nội bộ| Redis[(Railway Redis)]
```

Redis không được mở thêm TCP proxy public trong phiên này. Agent dùng biến tham chiếu `REDIS_URL` của Redis cùng project.

## Biến môi trường đã đặt trên nền tảng

| Biến | Giá trị hoặc cách quản lý |
| --- | --- |
| `AGENT_API_KEY` | Key ngẫu nhiên riêng của agent; được đặt qua stdin, không ghi giá trị trong bài/repo |
| `REDIS_URL` | Tham chiếu nội bộ `${{Redis.REDIS_URL}}`; không chép connection string/mật khẩu vào bài |
| `ENVIRONMENT` | `production` |
| `PORT` | `8000`; Docker CMD và HEALTHCHECK đọc biến này |
| `RATE_LIMIT_PER_MINUTE` | `10` |
| `DAILY_BUDGET_USD` | `1.0` — ngân sách mô phỏng của mock LLM |
| `REDIS_TIMEOUT_SECONDS` | `1.0` |

Không cấu hình API key LLM thật. Không thao tác nâng cấp gói hoặc thêm phương thức thanh toán; resource sử dụng hạn mức/credit hiện có của tài khoản. Credit cloud và ngân sách mock LLM là hai loại riêng. Giữ service hoạt động tới lúc được chấm, sau đó mới dọn cloud nếu không dùng tiếp.

## Kết quả HTTP thực tế

| Lệnh | Kết quả |
| --- | ---: |
| `GET /health` | 200 |
| `GET /ready` | 200 |
| `POST /ask` không có key | 401 |
| `POST /ask` có key đúng | 200 |

Bằng chứng có body response và thời điểm kiểm tra: [public_checks.json](reports/cp6/public_checks.json). Log cloud: [agent_build.log](reports/cp6/agent_build.log), [agent_runtime.log](reports/cp6/agent_runtime.log). Metadata project/deploy: [provisioning.json](reports/cp6/provisioning.json), [agent_deployments.json](reports/cp6/agent_deployments.json).

## Lệnh tự kiểm

Từ gốc repo, chạy script đã chuẩn bị:

```bash
python3 scripts/check_public_deployment.py --url https://agent-production-49b4e6b2.up.railway.app
```

Script đọc `AGENT_API_KEY` từ environment hoặc hỏi bằng prompt ẩn nếu terminal tương tác. Lấy key của **service agent** tại Railway → Variables, không gửi vào chat hoặc commit. Script không in/lưu key và không chuyển tiếp key qua redirect. Exit code 0 khi cả bốn trường hợp đạt; file kết quả mặc định ở `reports/cp6/public_checks.json`.

Bốn lệnh curl theo CP6, chỉ hiện mã HTTP:

```bash
BASE='https://agent-production-49b4e6b2.up.railway.app'
read -rsp 'Agent API key: ' AGENT_API_KEY
printf '\n'
export AGENT_API_KEY

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'
unset AGENT_API_KEY
```

Kết quả mong đợi, cũng là kết quả đã đo: `200`, `200`, `401`, `200`. Script tự kiểm đã được kiểm tra thêm bằng fixture local; [verifier_selfcheck.json](reports/cp6/verifier_selfcheck.json) ghi rõ fixture không phải bằng chứng cloud.

## Cách upload và lỗi môi trường đã xử lý

Lần upload đầu từ `/mnt/c/...` bị lỗi build context:

```text
header key "exclude-patterns" contains value with non-printable ASCII characters
```

`.dockerignore` Part 6 đã được xác nhận là ASCII/LF; không sửa code app để xử lý lỗi này. Đã copy đúng source/config sang filesystem Linux trong `/tmp`, bỏ file secret/cache và upload lại. Deployment sau đó thành công. Bằng chứng: [initial_build_logs.txt](reports/cp6/initial_build_logs.txt), [upload_source_sha256.json](reports/cp6/upload_source_sha256.json). Các file upload giữ nguyên SHA-256 so với source trong repo.

Đã thêm helper [stage_railway_source.py](scripts/stage_railway_source.py) để tái hiện cách chuẩn bị source an toàn. Ví dụ redeploy từ gốc repo, dùng lại project hiện có:

```bash
DEPLOY_DIR="$(python3 scripts/stage_railway_source.py)"
cd "$DEPLOY_DIR"
/tmp/lab14-cp6-tools/railway up . --path-as-root \
  --project 2f3faad2-01ba-47ce-996b-cbb3ffa77642 --environment production \
  --service agent --detach --json
```

CLI hiện tại được đặt ở `/tmp/lab14-cp6-tools/railway`, phiên bản 5.75.0; đường dẫn tạm có thể cần chuẩn bị lại ở môi trường khác. `--path-as-root` giữ Dockerfile/app đúng gốc build, tránh chọn nhầm Dockerfile ở gốc monorepo.

## Screenshots

- [Service running — trang public /health](screenshots/running.png).
- [Test results — ảnh báo cáo từ HTTP checks thật](screenshots/test.png). Đây là ảnh trang báo cáo đã render từ JSON, không phải dashboard Railway.
- [Railway dashboard — agent và Redis Online](screenshots/dashboard.png). Ảnh người học cung cấp, đã lưu nguyên bản từ Downloads.

Nguồn và thời điểm chụp: [screenshots_metadata.json](reports/cp6/screenshots_metadata.json).

## Tài liệu tham khảo

- [Railway CLI](https://docs.railway.com/cli), [upload một thư mục làm root](https://docs.railway.com/cli/up).
- [Railway Redis và biến kết nối nội bộ](https://docs.railway.com/databases/redis).
- [Báo cáo tương tự về upload từ Windows mount](https://station.railway.com/questions/railway-up-fails-at-build-context-load-9fc509af). Triệu chứng phù hợp với môi trường này; kết quả copy sang Linux/upload thành công đã được kiểm chứng trực tiếp.
