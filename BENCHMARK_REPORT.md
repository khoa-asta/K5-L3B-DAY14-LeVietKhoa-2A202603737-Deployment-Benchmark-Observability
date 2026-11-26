# Benchmark & Observability Report — Day 14

**Họ tên:** Lê Việt Khoa — **MSSV:** 2A202603737 — **Lớp:** L3B  
**Ngày chạy:** 2026-11-26 (UTC)  
**Môi trường:** WSL2 Linux x86_64, Intel Core i7-6820HQ 2.70GHz, 8 logical CPU, RAM 7.7 GiB; Docker Engine 29.1.3 / Compose 2.40.3. Develop: Python 3.12.3, FastAPI 0.115.0, Pydantic 2.9.0, Uvicorn 0.30.0, prometheus-client 0.26.0, httpx 0.27.2. Agent Docker: Python 3.11; giới hạn mỗi instance 0.5 CPU / 256 MB theo Compose.

Dùng mock LLM, không gọi provider bên ngoài. Cost là mô phỏng USD theo token ước lượng, không phải hóa đơn thực tế. Load test chạy trước khi sửa KB; eval baseline và sau sửa dùng cùng bộ 23 câu bất biến. Mỗi phép đo lấy lần chạy đã lưu, không lấy mẫu tốt nhất. Metadata/lệnh/exit code: `reports/cp7/environment.json`, `runs_baseline.json`, `runs_fixed.json`.

## 1. SLO của agent

| SLI | SLO | Lý do |
|---|---|---|
| p95 latency `/ask`, load test develop | ≤ 500 ms | Ngưỡng CLI của bài; kiểm soát trải nghiệm ở phần đuôi |
| Error rate `/ask`, load test develop | ≤ 2% | Có lỗi upstream mock 1%; vẫn cần giới hạn tỷ lệ thất bại |
| Accuracy trên golden dataset | ≥ 85%; cuối CP7 yêu cầu 100% | Chặn regression trong CI và sửa đủ hai thiếu sót KB đã biết |

Đây là ngưỡng benchmark theo CLI. Alert vận hành của stack dùng **error >5% liên tục 1 phút**, **p95 >1 giây liên tục 2 phút**; không đồng nhất hai bộ ngưỡng này. Percentile trong `load_test.py` chỉ tính request thành công; error rate tính trên toàn bộ request. Grafana/Prometheus histogram tính các request đã hoàn tất, gồm cả lỗi.

## 2. Benchmark hiệu năng (develop, `load_test.py`)

Mỗi lượt 300 request; có thêm một warm-up không tính vào bảng. Model `mock-llm-small`, latency 120 ms + jitter 0–60 ms + thành phần token, retrieval khoảng 20 ms; `MOCK_ERROR_RATE=0.01`, slow mặc định 0.03, slow thêm 1500 ms. Khởi động lại v2 khi đổi slow rate; không build/pull Docker trong lúc đo CP7.

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.16 | 201.3 | 231.7 | 1689.3 | 1.67% | PASS |
| 10 | 36.09 | 202.2 | 246.8 | 1706.5 | 0.33% | PASS |
| 50 | 93.89 | 246.9 | 367.2 | 1710.5 | 0.67% | PASS |
| 100 | 87.58 | 356.6 | 1397.2 | 1908.3 | 1.67% | FAIL (p95) |

RPS tăng từ 4.16 lên 93.89 khi tăng concurrency 1→50, nhưng c100 chỉ 87.58 RPS. Async giúp chồng thời gian chờ LLM; ở concurrency cao, scheduling, xử lý JSON/log, client cùng máy và số mẫu ngắn ảnh hưởng kết quả. Quan sát này không đủ xác định một bottleneck CPU riêng lẻ; c100 có p95 1397.2 ms nên vượt SLO. Bốn run ngắn 300 request có nhiễu random, chưa phải capacity planning dài hạn.

### 2.2 Tail latency

Ba lượt cùng concurrency 20, mỗi lượt 300 request, chỉ đổi `MOCK_SLOW_RATE`:

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 205.9 | 266.2 | 278.3 |
| 0.03 | 260.9 | 322.9 | 1727.1 |
| 0.1 | 417.6 | 1712.7 | 1736.1 |

Khi slow rate từ 0 lên 3%, p99 tăng từ 278.3 lên 1727.1 ms, còn p95 chỉ từ 266.2 lên 322.9 ms: p99 nhạy với nhóm request chậm hiếm. Khi tỷ lệ slow lên 10%, cả p95 và p99 đều vượt 1.7 giây, nhưng avg 417.6 ms vẫn dưới 500 ms. Đặt SLO theo average có thể bỏ sót trải nghiệm xấu này. Mỗi nhóm chỉ có 300 request nên percentile cao vẫn có sai số lấy mẫu.

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

Eval dùng `MOCK_ERROR_RATE=0`, `MOCK_SLOW_RATE=0` ở cả hai phiên bản và lần sửa KB để tập trung vào chất lượng, không so kết quả retry/lỗi ngẫu nhiên. Cách chấm của lab: chứa ≥60% keyword thì câu được tính đúng; 23/23 không đồng nghĩa chứng minh toàn bộ tính đúng ngữ nghĩa ngoài dataset.

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sửa KB) |
|---|---|---|---|
| Accuracy | 1/23 (4.35%) | 21/23 (91.30%) | 23/23 (100.00%) |
| Avg tokens / câu | 56.3 | 108.8 | 113.7 |
| p95 (ms) | 193.8 | 221.8 | 221.2 |
| Tổng cost (USD) | 0.000393 | 0.000758 | 0.000790 |
| Cost / câu đúng (USD) | 0.00039315 | 0.00003607 | 0.00003436 |
| Quality gate | FAIL (85%) | PASS (85%, 0 regression) | PASS (100%, 0 regression) |

| ID sai ban đầu | Keyword thiếu | Sửa KB |
|---|---|---|
| `security-02` | token, hết hạn, chữ ký | Entry JWT giải thích token có chữ ký số, thông tin user/thời điểm hết hạn và cách xác minh; so với API key cố định |
| `scaling-03` | cpu, memory, custom metrics | Entry Kubernetes HPA giải thích autoscale pod bằng CPU, memory hoặc custom metrics như RPS/độ dài queue |

Cả hai câu từ score 0 lên 1.0; giữ nguyên 21 câu đã đúng. Đồng bộ KB từ develop sang production. Giữ nguyên golden dataset và `check_production_ready.py`, kiểm bằng SHA-256 từ CP5.

V2 baseline dùng nhiều token hơn v1 (108.8 so với 56.3) và p95 cao hơn 28.0 ms vì retrieval/prompt dài hơn, nhưng cost/câu đúng giảm từ $0.00039315 xuống $0.00003607. Bản sửa KB tăng cost toàn bộ 23 câu từ $0.000758 lên $0.000790, đổi lại đạt đủ 23 câu và cost/câu đúng giảm tiếp xuống $0.00003436. Giá trị này phù hợp hơn cost/câu khi so phiên bản có chất lượng khác nhau.

Quality gate thật: v1 so với baseline v2 trả **exit 1**, 20 regression; xem `reports/cp7/eval_regression_v1.json` và log cùng tên. Workflow `.github/workflows/eval.yml` khởi động v2, đợi readiness, chạy ngưỡng 85% và baseline `reports/eval_v2.json`; exit 1 chặn job/merge khi branch protection yêu cầu job. Đã kiểm lệnh eval local, chưa xác nhận workflow chạy trên GitHub. Eval cuối local dùng `--min-accuracy 1.0 --baseline reports/eval_v2.json` đã exit 0.

## 4. Observability stack (production)

Chạy project `k5-day14-observability` trên máy local, độc lập với agent CP6 trên Railway. Stack: Nginx 1.28, Prometheus 3.16.0, Grafana 13.2.4, Jaeger 2.23.0, Locust 2.47.0 và agent v2; exact image IDs/digests trong `reports/cp8/images.json`. Đã sửa Dockerfile Part 7: đặt `PYTHONUSERBASE=/home/agent/.local` để Python tìm đúng thư viện được copy từ builder; giữ non-root (UID 999), một Uvicorn worker/container. Ghim base Python slim theo digest đã build thành công. Không thay code ứng dụng CP5 hay redeploy cloud.

### 4.1 Screenshot và đọc dashboard

- [x] [Grafana có tải, Golden Signals và các đồ thị](screenshots/grafana-dashboard.png).
- [x] [Jaeger trace chậm](screenshots/jaeger-slow-trace.png), mở span LLM.
- [x] [Jaeger trace lỗi](screenshots/jaeger-error-trace.png), có event exception.
- [x] [Prometheus Alerts](screenshots/prometheus-alert-firing.png), ít nhất hai alert cùng FIRING.

Ảnh là screenshot trình duyệt của UI thật. Grafana dùng cửa sổ lịch sử 10:39:12–10:44:12 UTC của lượt tải baseline, giữ nguyên mốc trước fault injection; metadata URL/thời điểm chụp trong `reports/cp8/screenshot_*_metadata.json`. Không tái dựng HTML dashboard từ số liệu. Bật renderer software của Chromium để các chart được vẽ đầy đủ.

Snapshot instant PromQL lúc **2026-11-26T10:44:12.885879+00:00**, sau khi chạy Locust web **30 users, ramp 5 users/s, 2 instance**:

| Chỉ số | Số đo |
|---|---|
| RPS `/ask` | 19.0121 |
| p95 HTTP | 293.286 ms |
| Average HTTP | 231.673 ms |
| Error rate | 0.8530% |
| Instances up | 2 |
| Cost burn (mock) | $4.9175/giờ |

Chênh lệch p95−avg là 61.613 ms. Average nhỏ hơn p95; p99 trên chart khoảng 1.8 giây cho thấy tail vẫn dài dù p95 khoảng 293 ms. Percentile Prometheus là nội suy theo histogram bucket, có thể khác percentile client tính từ từng request. Dashboard range query căn theo bước scrape và có thể khác nhẹ instant query ở bảng này.

**Nginx có chia đều cho hai instance?**

- `172.18.0.4:8000`: 9.2940 req/s, 48.88% traffic.
- `172.18.0.8:8000`: 9.7181 req/s, 51.12% traffic.

Gần cân bằng; không kỳ vọng hai số bằng tuyệt đối do thời gian request và cửa sổ rate hữu hạn. Chart 5 phút còn hiển thị lịch sử một/ba replica của hai lượt benchmark.

- input tokens/s: 1469.783.
- output tokens/s: 770.067.

Input lớn hơn output vì prompt gồm system prompt + câu hỏi + context retrieval, trong khi đáp án mock ngắn. Panel Tokens/s là stacked chart, nên đường output trên cùng là độ cao cộng dồn; đọc giá trị riêng bằng tooltip hoặc PromQL, không so trực tiếp độ cao hai đường.

`GET http://localhost:8080/metrics` trả **404** do Nginx chặn; Prometheus scrape từng agent qua DNS mạng nội bộ. Health/ready 200, thiếu key 401, có key 200 và có `X-Trace-ID`; chi tiết `reports/cp8/http_checks.json`. Stack dùng key demo của lab, không dùng provider API key.

### 4.2 Thí nghiệm phá hệ thống

Locust giữ 30 users/ramp 5. Dùng environment truyền vào Compose, không cần ghi secret hoặc tạo `.env`. Thời gian đo từ trước lệnh áp dụng cấu hình đến lần poll đầu thấy firing, bằng monotonic clock; poll mỗi 5 giây, độ phân giải khoảng 5 giây.

| # | Thay đổi thực hiện | Alert mục tiêu firing | Thời gian từ đổi cấu hình | Panel phản ánh |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2`, slow giữ 0.03 | `AgentHighErrorRate` | 87.676 s | Error rate, LLM calls error |
| B | `MOCK_SLOW_RATE=0.3`, giữ error=0.2 từ A | `AgentHighLatencyP95` | 148.888 s | HTTP p95/p99, LLM latency |
| C | Chưa chạy đổi model lớn | Không gán thời gian đo | Cost burn |
| D | Chưa chạy pause instance | Không gán thời gian đo | Instances up |
| E | Phân tích tình huống đổi v1; chưa áp dụng lên stack | Không có rule chất lượng trong cấu hình hiện tại | Version / retrieval; eval riêng |

Đã làm đủ hai thí nghiệm A/B. B chạy tiếp trên error=20% để có thể chụp hai alert lỗi và latency đồng thời. Chi tiết từng lần poll, `activeAt`, value và trạng thái trong `reports/cp8/fault_experiments.json`; snapshot từng giai đoạn `fault_A_metrics.json`, `fault_B_metrics.json`; API cuối `two_alerts_firing.json`.

`LLMCostBurnRateHigh` đã firing từ trước A vì tải benchmark đưa burn rate >$2/giờ; đây không phải bằng chứng đã làm C. Cost alert sau đó có thể hết firing khi tải giảm xuống 30 user. Thời gian tới firing không đúng bằng `for`: còn khởi động container, Docker DNS, cửa sổ rate 1 phút và chu kỳ scrape/evaluate 5 giây. Reset counter khi recreate container được `rate()` xử lý; traffic chuyển instance có thể có lỗi ở Nginx ngoài số liệu agent.

Alert rules đã được chạy bằng promtool với fixture nguyên bản: **SUCCESS**, xem `reports/cp8/promtool_tests.log`. Không hạ threshold hoặc rút ngắn `for` để ép ảnh firing.

**Vì sao E không báo lỗi chất lượng?** Các rule chỉ nhìn HTTP errors/latency, khả năng scrape và cost; v1 vẫn có thể trả HTTP 200 rất nhanh nhưng sai nội dung. Cần eval golden dataset ở CI để chặn triển khai kém hơn baseline; thêm online sampled eval, tỷ lệ phản hồi có grounding, phản hồi người dùng và cảnh báo theo score/version. Chỉ dùng label version/model hữu hạn, không đưa nội dung câu hỏi vào metric label. Dataset keyword nhỏ nên cần mở rộng câu paraphrase và đánh giá ngữ nghĩa khi vận hành thật.

### 4.3 Debug bằng trace

Trace chậm nhất trong **63 trace hoàn chỉnh** tìm thấy ở cửa sổ `2026-11-26T10:46:29.248513+00:00` → `2026-11-26T10:46:31.836152+00:00` (search depth 1000):

- `trace_id`: `c78c2f21a8f2293a63c8484e457081bb`.
- Toàn request: **1734.416374 ms**.
- Leaf span tốn thời gian nhất: **chat mock-llm-small**, **1711.586777 ms**, **98.6837%** tổng request.
- Retrieval: 19.052465 ms. Các parent span POST/agent.run bao phủ các bước con; không cộng tất cả span duration để tính tổng.
- Kết luận từ trace này: phần chờ LLM chiếm gần hết độ trễ; tối ưu retrieval nhỏ không xử lý được tail 1.7 giây.

Dòng JSON log thật có đúng trace ID trên:

```json
{"ts": "2026-11-26T10:46:32.525528+00:00", "level": "INFO", "service": "observable-agent", "instance": "aea7943ff550", "event": "llm_call", "trace_id": "c78c2f21a8f2293a63c8484e457081bb", "span_id": "3d6ea702999af61d", "request_id": "98ab171dff03", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 72, "output_tokens": 40, "cost_usd": 3.5e-05, "llm_ms": 1685.9}
```

Trường `llm_ms` trong mock log là độ trễ được tính trước khi `asyncio.sleep`; span Jaeger đo thời gian thực của lời gọi, gồm chờ scheduler và xử lý. Vì thế log 1685.9 ms và span 1711.586777 ms không cần trùng nhau; khi phân tích request thật dùng duration của trace.

Trace lỗi: `391990d8cd269552a29e4642dd03c0e0`, tổng **97.554432 ms**, HTTP 503; span `chat mock-llm-small` có status ERROR và event `exception`, type `utils.mock_llm.LLMError`, message `Upstream LLM error: 503 Service Unavailable (mock)`. Log tương ứng:

```json
{"ts": "2026-11-26T10:46:31.865897+00:00", "level": "INFO", "service": "observable-agent", "instance": "aa11f115c56c", "event": "llm_error", "trace_id": "391990d8cd269552a29e4642dd03c0e0", "span_id": "d0ec0eed9c105408", "request_id": "9ea4655fc060", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

Raw OTLP JSON trả từ Jaeger và các dòng log liên quan: `reports/cp8/jaeger_slow_trace.json`, `jaeger_error_trace.json`, `jaeger_*_matching_logs.jsonl`; phép tính duration/percentage ở `trace_analysis.json`. Truy xuất bằng [Jaeger API v3 chính thức](https://www.jaegertracing.io/docs/2.dev/architecture/apis/), dùng timestamp nanoseconds và trace ID hex, không giả lập trace. Hai raw trace đã được lưu trước khi dọn stack vì storage lab là memory.

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Hai lượt giữ nguyên v2 đã sửa KB, model nhỏ, slow 3%, lỗi 1%, 100 users, ramp 10 users/s, `-t 2m`. Mỗi user nghỉ 0.5–2 giây, task `/ask` trọng số 10 và `/health` trọng số 1. Bảng dưới chỉ dùng dòng **POST /ask** trong CSV; dòng Aggregated còn tính `/health`. Locust làm tròn percentile theo bucket; không kỳ vọng bằng percentile nội suy của `load_test.py`.

| Số instance | RPS /ask | p50 (ms) | p95 (ms) | p99 (ms) | Failures / requests |
|---|---|---|---|---|---|
| 1 | 59.71 | 210 | 780 | 1700 | 66/6867 (0.96%) |
| 3 | 61.61 | 200 | 240 | 1700 | 73/7143 (1.02%) |

P95 cải thiện 69.23% (780→240 ms); RPS tăng khoảng 3.18% (59.7099→61.6074). Một instance bị giới hạn 0.5 CPU và xử lý cả instrumentation/logging; thêm replica giảm tranh chấp và độ trễ phần lớn request. Đây là diễn giải phù hợp với kết quả, chưa phải profile CPU chứng minh một nguyên nhân duy nhất. P99 vẫn 1700 ms ở cả hai lượt do mock slow call thêm 1500 ms; scale không loại bỏ độ chậm upstream. RPS không tăng 3 lần vì đây là tải đóng với 100 user cố định, có thời gian nghỉ và thời gian chờ LLM.

Đã kiểm số replica bằng Docker và Prometheus tại thời điểm chạy: `reports/cp8/scale_1_replica_verification.json`, `scale_3_replica_verification.json`; snapshot cuối lượt ở `scale_1_metrics.json`, `scale_3_metrics.json`. Hai Locust exit code 1 do 503 mô phỏng, không phải thiếu file CSV; xem log và `*_command.json`.

Lưu ý khi chạy lại: `docker compose run locust` tự khởi động dependencies và có thể trả agent về `deploy.replicas=2`. Lượt đầu phát hiện sai số replica đã bị dừng, loại khỏi bảng và lưu riêng ở `reports/cp8/invalid_attempt_replicas2/`. Các lượt hợp lệ dùng **`run --no-deps`** sau khi stack đã sẵn sàng; đợi Docker DNS cập nhật 15 giây trước khi bắt đầu tải.

```bash
cd 06-lab-complete/benchmark-observability/production
docker compose -p k5-day14-observability up -d --build --scale agent=1
# Đợi /health và Prometheus thấy đúng 1 target khỏe; đợi thêm 15 giây.
docker compose -p k5-day14-observability run --no-deps --rm locust \
  -f /mnt/locust/locustfile.py --host http://nginx \
  --headless -u 100 -r 10 -t 2m --csv /mnt/results/scale_1
docker compose -p k5-day14-observability up -d --scale agent=3
# Đợi đúng 3 target khỏe và Docker DNS cập nhật.
docker compose -p k5-day14-observability run --no-deps --rm locust \
  -f /mnt/locust/locustfile.py --host http://nginx \
  --headless -u 100 -r 10 -t 2m --csv /mnt/results/scale_3
```

## 6. Kết luận

Ba điểm rút ra từ các phép đo (người học cần tự đọc và giải thích lại):

1. Concurrency tăng không bảo đảm RPS tăng tuyến tính; ở c100 độ trễ đã vượt SLO, còn scale replica giúp phần lớn request nhanh hơn nhưng không loại bỏ slow LLM tail.
2. Tăng chất lượng có thể tăng token/cost mỗi request nhưng giảm cost/câu đúng; quality gate bắt được lỗi mà dashboard hạ tầng vẫn xanh.
3. Metrics chỉ ra tình trạng, trace chỉ ra bước chậm/lỗi, JSON log có trace_id nối được sự kiện cụ thể; alert có `for` và phải được test bằng fixture lẫn fault injection thật.

Nếu vận hành thật: thêm external availability/latency probe và Nginx 502/504 metrics; theo dõi LLM timeout/retry/queue, token và cost theo model với budget cảnh báo, sampled quality/grounding score, cùng cảnh báo burn rate theo nhiều cửa sổ SLO. Mở rộng eval vượt bộ 23 câu keyword và kiểm chất lượng trên traffic đại diện.

Bài đo dùng mock trên một máy, không suy rộng throughput/cost này thành năng lực hay hóa đơn của provider thật. Đã lưu đủ JSON, CSV và bốn ảnh CP8 trước khi dọn stack local; không đổi dịch vụ Railway CP6.

Kiểm tra đóng gói cuối: **71/71 checks PASS**, đối chiếu JSON/CSV, raw trace/log, ảnh PNG và hash CP5; chi tiết `reports/cp8/verification.json`. CP7–CP8 đủ file yêu cầu. Đã bổ sung ảnh Railway người học lưu trong Downloads thành `screenshots/dashboard.png` của CP6; đủ bảy ảnh yêu cầu. Chưa commit/push hoặc nộp link lên LMS.
