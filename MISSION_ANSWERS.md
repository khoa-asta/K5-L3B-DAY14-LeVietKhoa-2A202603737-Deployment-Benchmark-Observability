# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

CP1 đã chạy hai bản mẫu develop và production, giữ nguyên source code. Các request được gọi thật qua HTTP trên `http://localhost:8000`, lần lượt từng app để tránh trùng cổng.

- Ngày chạy: 26/11/2026 (UTC).
- Python: 3.12.3 trên môi trường POSIX.
- Dependencies: FastAPI 0.115.0, Uvicorn 0.30.0, python-dotenv 1.0.1, theo requirements của Part 1.
- Môi trường chạy tạm: `/tmp/lab14-cp1-venv`, không đưa vào Git. Bản production chạy với `HOST=0.0.0.0`, `PORT=8000`, `DEBUG=false`, `ENVIRONMENT=staging`; không dùng API key LLM thật.
- Bằng chứng tổng hợp: [reports/cp1/results.json](reports/cp1/results.json). HTTP response và log gốc được giữ trong cùng thư mục.

### Exercise 1.1: Anti-patterns found

Các dòng dưới đây thuộc [develop/app.py](01-localhost-vs-production/develop/app.py).

| Vấn đề | Vị trí | Vì sao gây rủi ro khi triển khai? |
| --- | --- | --- |
| Hardcode API key | Dòng 17 | Secret có thể đi vào lịch sử Git; đổi key phải sửa code. Key trong bài là key giả để minh họa. |
| Hardcode URL database kèm tài khoản/mật khẩu | Dòng 18 | Làm lộ thông tin kết nối nếu dùng giá trị thật và gắn app với một môi trường cố định. |
| Cấu hình cố định trong source | Dòng 21–22 | Không thể thay đổi DEBUG/MAX_TOKENS bằng biến môi trường. Trong mẫu này hai biến được khai báo nhưng chưa được dùng để điều khiển endpoint. |
| Ghi API key vào log | Dòng 34 | Log trở thành một nơi phát tán secret, kể cả khi repository được giữ riêng tư. |
| Dùng print thay cho logging có cấu trúc | Dòng 33–38 | Thiếu mức độ log và cấu trúc ổn định để tìm kiếm, lọc và tổng hợp lỗi. |
| Không có endpoint health check | Các route ở dòng 25 và 30; ghi chú dòng 42 | Nền tảng thiếu endpoint kiểm tra sức khỏe riêng. Chạy thực tế `GET /health` trả 404. |
| Chỉ bind localhost | Dòng 51 | Client ngoài container không thể truy cập server qua interface mạng của container. |
| Cổng cố định 8000 | Dòng 52 | Không tuân theo biến `PORT` mà nền tảng triển khai cấp. |
| Luôn bật reload | Dòng 53 | Watcher/reloader dành cho phát triển làm phát sinh tiến trình và theo dõi file không cần thiết khi chạy thật. |

Ví dụ một vấn đề được bản production sửa: develop dùng `port=8000` ở dòng 52; [production/app.py](01-localhost-vs-production/production/app.py) dùng `port=settings.port` ở dòng 197, và [production/config.py](01-localhost-vs-production/production/config.py) dòng 18 đọc giá trị từ `PORT`.

### Exercise 1.2: Chạy bản develop

Khởi động từ `01-localhost-vs-production/develop/` bằng Python trong môi trường đã cài dependencies:

```bash
/tmp/lab14-cp1-venv/bin/python app.py
```

Gọi ở terminal khác:

```bash
curl -i -X POST "http://localhost:8000/ask?question=Hello"
```

Output thực tế, trích status và body từ [develop_ask_query.http](reports/cp1/develop_ask_query.http):

```http
HTTP/1.1 200 OK

{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

Mock có nhiều câu trả lời ngẫu nhiên, nên body có thể khác khi chạy lại.

Kiểm tra thêm để xác định giới hạn của bản develop:

| Request | Kết quả thực tế | Bằng chứng |
| --- | --- | --- |
| `GET /` | 200 | [develop_root.http](reports/cp1/develop_root.http) |
| `POST /ask?question=Hello` | 200 | [develop_ask_query.http](reports/cp1/develop_ask_query.http) |
| `POST /ask` với JSON `{"question":"Hello"}` | 422; thiếu trường query `question` | [develop_ask_json.http](reports/cp1/develop_ask_json.http) |
| `GET /health` | 404 | [develop_health.http](reports/cp1/develop_health.http) |

Nguyên nhân của 422: chữ ký `ask_agent(question: str)` nhận `question` từ query, không phải JSON body. App chạy và trả lời được chưa đủ để kết luận sẵn sàng cho production.

### Exercise 1.3: Chạy production và so sánh

Dừng bản develop trước, sau đó chạy từ `01-localhost-vs-production/production/`:

```bash
HOST=0.0.0.0 PORT=8000 DEBUG=false ENVIRONMENT=staging \
  /tmp/lab14-cp1-venv/bin/python app.py
```

Các giá trị được truyền trực tiếp qua environment. Mẫu code hiện không gọi `load_dotenv()`, nên chỉ sao chép `.env.example` thành `.env` rồi chạy `python app.py` sẽ không tự nạp file đó. Không cần key LLM thật để dùng mock; nếu đặt `ENVIRONMENT=production`, config còn yêu cầu có `AGENT_API_KEY`.

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'

curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

Output `/ask` thực tế, trích từ [production_ask_json.http](reports/cp1/production_ask_json.http):

```http
HTTP/1.1 200 OK

{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","model":"gpt-4o-mini"}
```

Trường `model` lấy từ cấu hình; hàm xử lý thực tế vẫn là `utils.mock_llm.ask`, không gọi OpenAI.

| Request | Kết quả thực tế | Bằng chứng |
| --- | --- | --- |
| `GET /` | 200; environment là `staging` | [production_root.http](reports/cp1/production_root.http) |
| `POST /ask` với JSON hợp lệ | 200 | [production_ask_json.http](reports/cp1/production_ask_json.http) |
| `POST /ask` với `question` rỗng | 422; `question field is required` | [production_ask_empty.http](reports/cp1/production_ask_empty.http) |
| `GET /health` | 200; `status=ok`, environment là `staging` | [production_health.http](reports/cp1/production_health.http) |
| `GET /ready` | 200; `ready=true` | [production_ready.http](reports/cp1/production_ready.http) |

#### Bảng so sánh

| Feature | Develop | Production | Tại sao quan trọng? |
| --- | --- | --- | --- |
| Config | Giá trị cố định trong `app.py` | `Settings` đọc environment và ép kiểu trong `config.py` | Thay đổi môi trường chạy mà không sửa source. |
| Secret | Key giả và URL database hardcode, còn in key ra log | Đọc key từ environment, endpoint không in key | Giảm nguy cơ lộ secret và hỗ trợ đổi key. |
| Host / port | `localhost:8000` | `settings.host` / `settings.port`, mặc định host `0.0.0.0` | Cho phép truy cập qua mạng container và dùng cổng nền tảng cấp. |
| Reload | Luôn `True` | Phụ thuộc `DEBUG`, mặc định `false` | Tránh chạy reloader khi triển khai. |
| Health check | Không có; thực đo 404 | `/health` thực đo 200, có uptime/version/environment | Có endpoint riêng để kiểm tra process và hỗ trợ vận hành. |
| Readiness | Không có | `/ready` kiểm tra cờ `is_ready`; thực đo 200 sau startup | Cho biết thời điểm app sẵn sàng. Mẫu Part 1 chưa kiểm tra kết nối Redis/database thật. |
| Logging | `print()`, có in key giả | Có ý định dùng logging dạng JSON, nhưng cấu hình hiện còn hạn chế được ghi bên dưới | Cần log hợp lệ và đầy đủ để hệ thống thu thập log có thể xử lý. |
| Shutdown | Không có lifespan cleanup riêng; Uvicorn vẫn có cơ chế dừng mặc định | Có startup/shutdown trong lifespan; thử SIGTERM trả request 200 và exit 0 | Cho request đang xử lý có cơ hội hoàn thành và đóng tài nguyên trước khi thoát. |
| Input | Query parameter | JSON body, kiểm tra câu hỏi rỗng | Client phải gửi đúng hợp đồng API và nhận mã lỗi rõ ràng. |
| CORS | Không cấu hình middleware | Có middleware với origins đọc từ env; mặc định `*` | Có thể giới hạn frontend được phép truy cập từ trình duyệt khi cấu hình phù hợp. CORS không thay thế authentication. |

#### Quan sát logging của code mẫu

Lần chạy không đặt `OPENAI_API_KEY` xuất hiện dòng sau trong [production.log](reports/cp1/production.log):

```text
WARNING:root:OPENAI_API_KEY not set — using mock LLM
```

`config.py` dòng 45 gọi `logging.warning()` ngay khi được import ở `app.py` dòng 24. Lệnh này tạo root handler mặc định trước `logging.basicConfig()` ở `app.py` dòng 28. Vì vậy cấu hình basicConfig sau đó không thay thế handler đã có: warning không phải JSON và các app log mức INFO không xuất hiện trong lần chạy này.

Ngoài ra, formatter ở `app.py` dòng 30 chèn thẳng `%(message)s` vào một chuỗi JSON, trong khi các log event lại truyền `json.dumps(...)`; cách này chưa đảm bảo escape dấu nháy hợp lệ. Khi tự làm Part 6 cần formatter serialize toàn bộ record đúng cách. CP1 giữ nguyên code mẫu và ghi lại hạn chế quan sát được.

#### Kiểm tra SIGTERM

Trong lần chạy production, gửi một request `/ask`, đợi 0,05 giây rồi gửi SIGTERM đến process app. Kết quả:

- Request vẫn trả **HTTP 200**, curl exit code **0**.
- Process app thoát với exit code **0**.
- Uvicorn ghi `Application shutdown complete.`
- Bằng chứng: [production_ask_during_shutdown.http](reports/cp1/production_ask_during_shutdown.http), [production.log](reports/cp1/production.log) và trường `production_shutdown` trong [results.json](reports/cp1/results.json).

Đây là quan sát cho request mock ngắn trong lần chạy này, chưa phải bảo đảm cho mọi loại tác vụ dài hoặc mọi cấu hình worker. Cả hai app đã được dừng sau khi lấy bằng chứng.

### Tự kiểm CP1

- [x] Chỉ ra ít nhất 5 anti-pattern, có vị trí source.
- [x] Gọi được bản develop và lưu output thực tế.
- [x] Chạy bản production, gọi `/ask`, `/health`, `/ready`.
- [x] Có bảng so sánh kèm lý do và ví dụ vấn đề được sửa.
- [x] Phân biệt hành vi thực tế với ý định của code mẫu, đặc biệt phần logging.

## Part 2: Docker

CP2 đã build và chạy hai image từ gốc repo, sau đó chạy stack Compose riêng với project `k5-day14-docker`. Không sửa Dockerfile hoặc source của bài mẫu.

- Ngày chạy: 2026-11-26 (UTC).
- Docker Engine: 29.1.3; Docker Compose: 2.40.3+ds1-0ubuntu1~24.04.1.
- Bằng chứng: [reports/cp2/results.json](reports/cp2/results.json), các file HTTP response, build log và log Compose trong cùng thư mục.

### Exercise 2.1: Dockerfile questions

1. **Base image:** `python:3.11`, khai báo bởi `FROM` trong [Dockerfile develop](02-docker/develop/Dockerfile). Image có Python cùng môi trường hệ điều hành để cài dependencies và chạy app. Đây là biến thể đầy đủ; production dùng `python:3.11-slim`.
2. **Working directory:** `/app`. `WORKDIR /app` đặt thư mục làm việc cho các lệnh phía sau; ví dụ `COPY ... .` đưa file vào `/app`, còn `CMD ["python", "app.py"]` chạy `/app/app.py`.
3. **Vì sao COPY requirements trước source:** layer cài dependencies có thể được dùng lại nếu requirements và các layer trước đó không đổi. Chỉ sửa source thì Docker không phải cài lại toàn bộ thư viện. Nếu copy mọi source trước `pip install`, một thay đổi code cũng có thể làm mất cache của bước cài dependencies.
4. **CMD và ENTRYPOINT:** `CMD` đặt lệnh/đối số mặc định và có thể bị thay bằng command sau tên image, ví dụ `docker run --rm my-agent:develop python --version`. `ENTRYPOINT` đặt chương trình chính; đối số sau tên image thường được truyền thêm cho chương trình đó, còn muốn thay ENTRYPOINT thì dùng `--entrypoint`. Khi kết hợp cả hai, CMD thường cung cấp các đối số mặc định cho ENTRYPOINT. Cú pháp exec dạng mảng giúp tránh một shell trung gian.

### Exercise 2.2: Build và chạy develop

Build từ gốc repo để đường dẫn `COPY` khớp build context:

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run -d --name k5-day14-cp2-develop -p 127.0.0.1:8000:8000 my-agent:develop
curl -i http://localhost:8000/health
curl -i -X POST "http://localhost:8000/ask?question=What%20is%20Docker%3F"
```

Output thực tế của `/ask`, trích từ [develop_ask_query.http](reports/cp2/develop_ask_query.http):

```http
HTTP/1.1 200 OK

{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

Bản develop nhận query parameter. Kiểm tra thêm JSON body trả 422, đúng với chữ ký endpoint hiện tại; xem [develop_ask_json.http](reports/cp2/develop_ask_json.http). Health check trả 200 trong [develop_health.http](reports/cp2/develop_health.http).

Sau khi thử đã dừng và xóa container develop để trả cổng 8000; vẫn giữ image cho lần thực hành sau.

### Exercise 2.3: Multi-stage build và dung lượng image

```bash
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images my-agent
docker image inspect my-agent:develop my-agent:advanced
```

Output `docker images my-agent` thực tế, giữ nguyên trong [docker_images.txt](reports/cp2/docker_images.txt):

```text
IMAGE               ID             DISK USAGE   CONTENT SIZE   EXTRA
my-agent:advanced   d275b97979ad        240MB         57.4MB        
my-agent:develop    13ea94e27f97       1.67GB          426MB        
WARNING: This output is designed for human readability. For machine-readable output, please use --format.
```

Trên Docker Engine 29.1.3 của lần chạy này, bảng hiển thị riêng `DISK USAGE` và `CONTENT SIZE`. Dùng `DISK USAGE` để so sánh chính; lấy số byte từ Docker API image-list, lưu tại [image_summaries.json](reports/cp2/image_summaries.json), để tránh sai số làm tròn. Trường `Size` của `docker image inspect` trong lần chạy này khớp `CONTENT SIZE`, nên ghi riêng để không trộn hai loại số đo. Quy ước MB trong bảng dưới là 1.000.000 byte:

| Image | Disk usage (byte) | Disk usage (MB) | Content size (MB) |
| --- | ---: | ---: | ---: |
| `my-agent:develop` | 1667794165 | 1667.79 | 426.32 |
| `my-agent:advanced` | 239817498 | 239.82 | 57.41 |

```text
% giảm = (develop − advanced) / develop × 100
       = (1667794165 − 239817498) / 1667794165 × 100
       = 85.62%
```

Đây là số Docker báo trên máy lúc chạy. Disk usage mỗi image có thể tính cả layer dùng chung, nên không cộng các hàng để suy ra dung lượng ổ đĩa độc lập. Nếu chỉ so content size, mức giảm là 86.53%; báo cáo này chọn mức giảm disk usage 85.62% làm kết quả chính.

**Hai stage trong [Dockerfile production](02-docker/production/Dockerfile):**

- `builder`: dùng Python slim, cài `gcc`, `libpq-dev`, rồi cài Python dependencies bằng `pip install --user` vào `/root/.local`.
- `runtime`: bắt đầu từ image Python slim mới, copy dependencies từ builder vào `/home/appuser/.local`, copy app và mock utils, rồi chạy bằng user `appuser`. Có HEALTHCHECK và lệnh Uvicorn với hai worker.

Image cuối nhỏ hơn nhờ dùng base slim và chỉ mang kết quả cần để chạy từ builder; compiler và build dependencies của stage đầu không đi vào runtime. Phép so sánh này đồng thời thay cả base image lẫn cách chia stage, nên không thể quy toàn bộ phần trăm giảm riêng cho multi-stage.

Đã chạy thử image advanced độc lập: `/health`, `/ready` và `POST /ask` với JSON đều trả 200. Danh tính process khi `docker exec ... id` là:

```text
uid=999(appuser) gid=999(appuser) groups=999(appuser)
```

Xem [advanced_identity.txt](reports/cp2/advanced_identity.txt), [advanced_health.http](reports/cp2/advanced_health.http), [advanced_ready.http](reports/cp2/advanced_ready.http) và [advanced_ask_json.http](reports/cp2/advanced_ask_json.http). Container standalone cũng đã được dừng và xóa sau khi kiểm tra.

### Exercise 2.4: Docker Compose stack

Chạy từ `02-docker/production/`, với `.env.local` trống và được Git ignore:

```bash
touch .env.local
docker compose -p k5-day14-docker config --quiet
docker compose -p k5-day14-docker up -d --build --wait --wait-timeout 180
docker compose -p k5-day14-docker ps
```

Sơ đồ cấu hình:

```mermaid
flowchart LR
    Client[Client trên host] -->|HTTP cổng 80| Nginx[Nginx reverse proxy]
    Nginx -->|agent:8000| Agent[Agent: 1 container, 2 worker]
    Agent -.->|REDIS_URL: redis:6379| Redis[Redis]
    Agent -.->|QDRANT_URL: qdrant:6333| Qdrant[Qdrant]
    Redis --> RedisVolume[(redis_data)]
    Qdrant --> QdrantVolume[(qdrant_data)]
```

Đường nét đứt biểu thị kết nối đã cấu hình bằng biến môi trường; `main.py` hiện dùng mock LLM và chưa thực hiện truy vấn Redis/Qdrant trong `/ask`.

| Service | Vai trò và cách liên lạc |
| --- | --- |
| `nginx` | Nhận HTTP ở cổng host 80, chuyển tiếp đến `agent:8000`; có rate limit và proxy headers. Compose có publish 443 nhưng mẫu Nginx chưa cấu hình TLS. |
| `agent` | App FastAPI, chạy một container với hai Uvicorn worker, không publish cổng trực tiếp ra host. Chỉ khởi động sau khi Redis và Qdrant healthy. |
| `redis` | Dịch vụ lưu key/value, được cấu hình cho session/cache, có volume và health check `redis-cli ping`. |
| `qdrant` | Vector database, được cấu hình cho RAG, có volume và health check kết nối TCP cổng 6333. |

Các service cùng network Compose `internal`, tìm nhau bằng service name qua DNS Docker. Tên network này không đồng nghĩa với cấu hình `internal: true`; file hiện không đặt tùy chọn đó. Cấu hình mặc định chạy **1 container agent, 2 worker**, chưa scale thành nhiều container.

Output trạng thái stack trước khi dọn, giữ trong [compose_ps.txt](reports/cp2/compose_ps.txt):

```text
NAME                       IMAGE                   COMMAND                  SERVICE   CREATED          STATUS                    PORTS
k5-day14-docker-agent-1    k5-day14-docker-agent   "uvicorn main:app --…"   agent     17 seconds ago   Up 5 seconds (healthy)    8000/tcp
k5-day14-docker-nginx-1    nginx:alpine            "/docker-entrypoint.…"   nginx     17 seconds ago   Up 5 seconds              0.0.0.0:80->80/tcp, [::]:80->80/tcp, 0.0.0.0:443->443/tcp, [::]:443->443/tcp
k5-day14-docker-qdrant-1   qdrant/qdrant:v1.9.0    "./entrypoint.sh"        qdrant    17 seconds ago   Up 16 seconds (healthy)   6333-6334/tcp
k5-day14-docker-redis-1    redis:7-alpine          "docker-entrypoint.s…"   redis     17 seconds ago   Up 16 seconds (healthy)   6379/tcp
time="2026-11-26T08:13:41Z" level=warning msg="/mnt/c/Khoa/VinUni/Lab14/K5-L3B-DAY14-LeVietKhoa-2A202603737-Deployment-Benchmark-Observability/02-docker/production/docker-compose.yml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion"
```

Kiểm tra qua Nginx:

```bash
curl -i http://localhost/health
curl -i -X POST http://localhost/ask   -H 'Content-Type: application/json'   -d '{"question":"Explain microservices"}'
```

Output `/ask` thực tế từ [nginx_ask_json.http](reports/cp2/nginx_ask_json.http):

```http
HTTP/1.1 200 OK

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

`GET /`, `/health`, `/ready` và `POST /ask` qua Nginx đều trả 200; response có header `server: nginx`. Đã kiểm tra `redis-cli ping` trả `PONG` và `nginx -t` thành công. Xem [nginx_health.http](reports/cp2/nginx_health.http), [nginx_root.http](reports/cp2/nginx_root.http), [nginx_ready.http](reports/cp2/nginx_ready.http), [redis_ping.txt](reports/cp2/redis_ping.txt) và [nginx_config_check.txt](reports/cp2/nginx_config_check.txt).

HEALTHCHECK đánh dấu trạng thái healthy/unhealthy; riêng Docker không tự restart container chỉ vì unhealthy. `restart: unless-stopped` áp dụng khi process container thoát. Nginx mẫu cũng không tự đọc trạng thái Docker health để loại upstream.

Đã lưu log trước khi dọn bằng `docker compose -p k5-day14-docker logs`, sau đó chạy:

```bash
docker compose -p k5-day14-docker down -v
```

Các container, network và hai volume được tạo riêng cho lần chạy CP2 đã được xóa; image/build cache được giữ lại. Lệnh dọn trả mã 0; không còn container hay volume mang project label `k5-day14-docker`. Bằng chứng: [compose_services.log](reports/cp2/compose_services.log), [compose_down.log](reports/cp2/compose_down.log) và [results.json](reports/cp2/results.json).

### Tự kiểm CP2

- [x] Trả lời đủ bốn câu Exercise 2.1.
- [x] Build và gọi được container develop.
- [x] Build và gọi được container production, xác nhận user non-root.
- [x] Có output `docker images`, số byte/MB và phần trăm chênh lệch thực đo.
- [x] Có sơ đồ stack và giải thích cách các service giao tiếp.
- [x] Stack chạy đủ bốn service; gọi API qua Nginx thành công.
- [x] Lưu bằng chứng, dọn tài nguyên của lần chạy.

## Part 3: Cloud Deployment (CP6)

### Exercise 3.1: Deploy Railway

Đã deploy **agent Part 6** cùng Redis trong project `day14-production-agent`, environment `production`. Không deploy lại app mẫu trong `03-cloud-deployment/`.

- Public base URL: `https://agent-production-49b4e6b2.up.railway.app`; [mở /health](https://agent-production-49b4e6b2.up.railway.app/health).
- [Project dashboard](https://railway.com/project/2f3faad2-01ba-47ce-996b-cbb3ffa77642).
- Deployment thành công: `8683509d-30a9-4ef4-9a02-b292118ab2ed`.
- CLI đăng nhập qua browserless flow do người học xác nhận, sau đó tạo project, Redis và service agent; secret đặt qua biến môi trường, không hardcode.
- Agent nối Redis bằng tham chiếu `REDIS_URL` nội bộ; `/ready` đã trả 200 qua URL public.
- Code nguồn đã giữ nguyên so với bản CP5 đạt PASS 12/12. Lỗi đóng gói khi upload từ Windows mount được xử lý bằng bản sao trên filesystem Linux; xem [DEPLOYMENT.md](DEPLOYMENT.md).

| Tự kiểm CP6 trên URL public | HTTP thực tế |
| --- | ---: |
| `GET /health` | 200 |
| `GET /ready` | 200 |
| `POST /ask` thiếu API key | 401 |
| `POST /ask` đúng API key | 200 |

Kết quả đo tại `2026-11-26T09:57:40.295244+00:00`, lưu trong [public_checks.json](reports/cp6/public_checks.json). Có [ảnh service running](screenshots/running.png), [ảnh báo cáo test thật](screenshots/test.png). Ảnh dashboard Railway do người học cung cấp đã được lưu tại [screenshots/dashboard.png](screenshots/dashboard.png), thấy cả agent và Redis Online; đủ bộ ba ảnh CP6.

### Exercise 3.2: So sánh Railway và Render

Chọn Railway làm nền tảng chính; nền tảng còn lại nộp phần so sánh theo rubric, không cần deploy thêm.

| Nội dung | [railway.toml](06-lab-complete/railway.toml) | [render.yaml](06-lab-complete/render.yaml) | Ý nghĩa |
| --- | --- | --- | --- |
| Định dạng | TOML, cấu hình build/deploy cho service | YAML Blueprint, danh sách `services` | Cách mô tả tài nguyên khác nhau; không thể dùng thay trực tiếp cho nhau |
| Build | `builder="DOCKERFILE"`, `dockerfilePath="Dockerfile"` | `runtime: docker`, `dockerfilePath: ./Dockerfile` | Cả hai dùng cùng Dockerfile đã kiểm tra |
| Gốc source | Lần này CLI upload `06-lab-complete/` làm archive root | `rootDir: 06-lab-complete` tính trong repo | Phải chọn đúng thư mục để COPY/import hoạt động |
| Health check | `healthcheckPath="/health"` | `healthCheckPath: /health` | Nền tảng kiểm tra liveness khi deploy |
| Secret | Đặt qua Railway Variables; Redis dùng biến tham chiếu service | `AGENT_API_KEY` dùng `generateValue`, `REDIS_URL` dùng `sync: false` | Không ghi secret trong source config |
| Redis | Đã tạo service Redis riêng và liên kết biến | File hiện tại chỉ khai báo web; cần Redis riêng và điền URL | Agent cần Redis thật để readiness và guards hoạt động |
| Cổng | CMD đọc `PORT`; lần deploy đặt 8000 và domain trỏ cổng 8000 | Cùng CMD đọc `PORT` do môi trường cấp | Không cố định cổng trong code ứng dụng |

Tham khảo [Railway Dockerfiles](https://docs.railway.com/builds/dockerfiles) và [Render Blueprint reference](https://render.com/docs/blueprint-spec). So sánh dựa trên file thực tế của bài và tài liệu nền tảng, không khẳng định đã deploy Render.

### Exercise 3.3: Mô tả pipeline Cloud Run

Đã đọc [cloudbuild.yaml](03-cloud-deployment/production-cloud-run/cloudbuild.yaml) và [service.yaml](03-cloud-deployment/production-cloud-run/service.yaml); không tạo tài khoản hoặc deploy GCP.

1. Bước `test` dùng Python slim, cài requirements/pytest rồi chạy `pytest tests/`.
2. Bước `build`, phụ thuộc `test`, build image Docker gắn tag theo `$COMMIT_SHA` và `latest`, tận dụng cache image trước.
3. Bước `push` đẩy các tag lên Container Registry của project.
4. Bước `deploy` dùng gcloud triển khai image lên Cloud Run tại `asia-southeast1`, đặt giới hạn instance/tài nguyên và đọc secret từ Secret Manager.
5. `service.yaml` mô tả runtime declaratively: image, cổng, concurrency, resource limits, env/secret cùng liveness/startup probe.

Đây là mẫu minh họa: script bước test hiện chưa có `set -e` và còn `echo` sau pytest, nên nếu dùng thật cần bảo đảm pytest fail làm bước build dừng; không suy diễn mẫu đã chạy CI thành công trong bài này.

### Tự kiểm CP6

- [x] Agent Part 6 chạy public trên nền tảng chính, có Redis.
- [x] Đặt API key và các biến môi trường trên nền tảng, không đưa giá trị secret vào bài.
- [x] Bốn HTTP check trả 200/200/401/200, lưu JSON thực tế.
- [x] Có `DEPLOYMENT.md`, ảnh running và ảnh kết quả kiểm tra.
- [x] So sánh cấu hình nền tảng còn lại và mô tả pipeline Cloud Run.
- [x] Đã lưu `screenshots/dashboard.png` từ ảnh người học đặt trong Downloads; kiểm tra trực quan cả agent và Redis Online, hash nguồn và đích giống nhau.

## Part 4: API Security (CP3)

### Môi trường và nguồn bằng chứng

- Ngày chạy tiếp phần còn lại: 2026-11-26 (UTC); Python 3.12.3, FastAPI 0.115.0, Uvicorn 0.30.0, PyJWT 2.15.1.
- Người học đã tự cài requirements, khởi động bản develop và gọi thiếu key, nhận **401**; giữ nguyên file [develop_missing_key.http](reports/cp3/develop_missing_key.http) đã có trước lần AI chạy tiếp.
- AI chạy lần lượt hai app bằng `python -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1` trong thư mục tương ứng, không bật reloader; không sửa source mẫu. Base URL thực tế: `http://127.0.0.1:8000`.
- Key của agent và secret ký JWT được tạo ngẫu nhiên cho lần thử local, truyền bằng biến môi trường, không lưu giá trị vào bài. Token chỉ giữ trong bộ nhớ và che trước khi lưu response đăng nhập.
- Dùng mock LLM có sẵn, không gọi OpenRouter/Gemini/OpenAI và không phát sinh chi phí LLM thật.
- Tổng hợp kết quả: [reports/cp3/results.json](reports/cp3/results.json). Đã dừng hai server do AI tạo sau khi lấy bằng chứng.

### Exercise 4.1: API Key authentication

Trong [develop/app.py](04-api-gateway/develop/app.py), `API_KEY` được đọc từ biến môi trường `AGENT_API_KEY`. `APIKeyHeader(name="X-API-Key", auto_error=False)` lấy key từ request; `verify_api_key()` được nối vào `/ask` qua `Depends`.

| Trường hợp | Hành vi thực đo | Bằng chứng |
| --- | --- | --- |
| Thiếu `X-API-Key` | 401 Unauthorized | [Người học tự chạy](reports/cp3/develop_missing_key.http), [AI kiểm tra lại](reports/cp3/develop_missing_key_agent.http) |
| Có đúng key | 200 OK, nhận câu trả lời mock | [develop_valid_key.http](reports/cp3/develop_valid_key.http) |
| Có key sai | 403 Forbidden | [develop_invalid_key.http](reports/cp3/develop_invalid_key.http) |

Output `curl -i` thiếu key do người học tự chạy:

```http
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 08:37:59 GMT
server: uvicorn
content-length: 67
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

Output `curl -i` đúng key của lần chạy tiếp:

```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:41:19 GMT
server: uvicorn
content-length: 122
content-type: application/json

{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

**Cách đổi key:** tạo giá trị mới, cập nhật `AGENT_API_KEY` rồi khởi động lại app vì code đọc biến lúc import; cập nhật key tương ứng ở client. Trong hệ thống nhiều instance phải cập nhật đồng bộ. Key này là thông tin xác thực API do mình quản lý, khác với key dùng để gọi nhà cung cấp LLM.

Code mẫu develop còn in key khi chạy `python app.py`; không dùng key nhà cung cấp thật ở đây. Lần AI chạy tiếp dùng Uvicorn CLI nên không chạy đoạn in key trong `if __name__ == "__main__"`.

### Exercise 4.2: JWT authentication

Luồng của [production/auth.py](04-api-gateway/production/auth.py):

1. Client gửi JSON tài khoản demo `student` / `demo123` đến **`POST /auth/token`**.
2. `authenticate_user()` kiểm tra tài khoản; sai tài khoản hoặc mật khẩu thì trả 401.
3. `create_token()` tạo JWT ký bằng HS256 với `JWT_SECRET`, chứa `sub`, `role`, `iat`, `exp`; thời hạn 60 phút.
4. Client gửi `Authorization: Bearer <token>` khi gọi `POST /ask`.
5. `verify_token()` xác minh chữ ký và thời hạn, trả thông tin user cho endpoint. Thiếu hoặc hết hạn token trả 401; token không hợp lệ trả 403 theo code mẫu.

Response đăng nhập đã che token tại [production_token_redacted.http](reports/cp3/production_token_redacted.http). Các HTTP header được giữ từ response gốc; body đã được che token nên độ dài body đã khác giá trị `Content-Length` ban đầu.

| Trường hợp đã gọi HTTP thật | Kết quả | Bằng chứng |
| --- | --- | --- |
| Đăng nhập sai mật khẩu | 401 | [production_invalid_login.http](reports/cp3/production_invalid_login.http) |
| Gọi `/ask` thiếu token | 401 | [production_missing_token.http](reports/cp3/production_missing_token.http) |
| Gọi `/ask` với token không hợp lệ | 403 | [production_invalid_token.http](reports/cp3/production_invalid_token.http) |
| Đăng nhập đúng tài khoản demo | 200, nhận JWT | [production_token_redacted.http](reports/cp3/production_token_redacted.http) |
| Gọi `/ask` bằng JWT vừa được cấp | 200 | [production_valid_token.http](reports/cp3/production_valid_token.http) |

Tài khoản và cơ chế xác thực của Part 4 là ví dụ học tập; Part 6 có hợp đồng API key riêng, yêu cầu cả thiếu và sai key đều trả 401.

### Exercise 4.3: Rate limiting

**Thuật toán thực tế:** sliding window lưu từng timestamp trong `deque` cho mỗi username, thường gọi là sliding-window log. Dù chú thích file gọi là “Sliding Window Counter”, code đang giữ timestamp từng request thay vì chỉ một bộ đếm.

- Mỗi lần gọi, xóa các timestamp cũ hơn 60 giây.
- Nếu số timestamp còn lại đã chạm giới hạn thì trả 429, kèm `Retry-After` và các header `X-RateLimit-*`.
- Nếu chưa chạm giới hạn, thêm timestamp mới và cho request đi tiếp.
- Role `user` (`student`) có giới hạn **10 request/60 giây**; role `admin` (`teacher`) có giới hạn **100 request/60 giây**. Admin không được bỏ qua hoàn toàn rate limit; endpoint chọn limiter có giới hạn cao hơn theo role.

Đã lấy JWT của `student` và chạy **vòng lặp 20 lệnh curl thật** liên tục vào `/ask`, trên một process mới chưa có request `/ask` hợp lệ trước đó:

| Vị trí trong vòng lặp | Kết quả thực đo |
| --- | --- |
| Request 1–10 | 10 lần 200 |
| Request 11–20 | 10 lần 429 |

Toàn bộ output nằm trong [production_rate_limit.txt](reports/cp3/production_rate_limit.txt). Request đầu tiên bị giới hạn, có header hướng dẫn chờ:

```http
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 08:41:22 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795682542
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

Vòng lặp tương đương để tự chạy lại, sau khi đã lấy token vào biến `TOKEN` và để cửa sổ rate limit trống:

```bash
for i in {1..20}; do
  curl -sS -i -w '\n' -X POST http://localhost:8000/ask \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' \
    -d '{"question":"Test rate limit"}'
done
```

State limiter hiện ở RAM nên mất khi restart và không chia sẻ giữa các worker/instance. Để triển khai nhiều instance, cần lưu và cập nhật state dùng chung, chẳng hạn bằng Redis. Lần kiểm tra CP3 chạy một worker để đo đúng giới hạn của bản mẫu.

### Exercise 4.4: Cost guard

Theo hướng dẫn K5, chạy và phân tích [production/cost_guard.py](04-api-gateway/production/cost_guard.py) có sẵn, không viết lại code mẫu.

**Luồng xử lý:** xác minh JWT → rate limit → `check_budget(username)` → gọi mock LLM → `record_usage(...)`. Số token được giả lập bằng số từ nhân 2, không phải token count từ một nhà cung cấp thật.

Chi phí được tính bằng các hằng số trong file, chỉ dùng cho mô phỏng bài lab:

```text
cost_usd = input_tokens / 1000 × PRICE_PER_1K_INPUT_TOKENS
         + output_tokens / 1000 × PRICE_PER_1K_OUTPUT_TOKENS
```

- Budget user mặc định: **1 USD/ngày**; đã dùng hết thì ném HTTPException **402**.
- Budget chung mặc định: **10 USD/ngày**; đã dùng hết thì ném HTTPException **503**.
- Có warning khi usage của user đạt ít nhất 80% budget.
- `record_usage()` cộng token, số request và chi phí sau khi LLM trả lời.
- `/me/usage` cung cấp số đã dùng và số còn lại. Trong response `/ask`, trường `usage.budget_remaining_usd` của mẫu đang được gán `total_cost_usd`, nên tên trường đó không phản ánh đúng giá trị; dùng `/me/usage` để đọc remaining đúng.

Usage thực tế sau 10 request thành công, lấy từ [production_usage.http](reports/cp3/production_usage.http):

| Chỉ số | Giá trị trong lần chạy |
| --- | ---: |
| Request ghi nhận | 10 |
| Input tokens giả lập | 60 |
| Output tokens giả lập | 308 |
| Chi phí giả lập đã dùng (USD) | 0.000194 |
| Budget user (USD) | 1.0 |
| Budget còn lại (USD) | 0.999806 |

**Kiểm tra có kiểm soát hai nhánh budget:** tạo hai instance `CostGuard` riêng trong tiến trình kiểm tra, không thay cấu hình hay source server. Mỗi instance được ghi usage giả lập 1.000 input + 1.000 output token bằng chính `record_usage()`, tính được 0,000750 USD. Sau đó gọi `check_budget()`:

| Thử nghiệm trực tiếp module | Kết quả thực tế |
| --- | --- |
| Budget user 0,000001 USD; budget chung 10 USD | HTTPException có `status_code=402` |
| Budget user 1 USD; budget chung 0,000001 USD | HTTPException có `status_code=503` |

Bằng chứng: [cost_guard_checks.json](reports/cp3/cost_guard_checks.json). Đây là phép gọi trực tiếp module với usage giả lập, **không phải HTTP response 402/503 từ endpoint** và không có hóa đơn thật.

**Giới hạn của bản mẫu và cách làm khi triển khai:** usage hiện lưu trong RAM; record theo user được tạo lại khi ngày đổi theo đồng hồ cục bộ. `_global_today` được khai báo nhưng chưa dùng để reset tổng chi phí chung, nên chưa thể khẳng định budget chung tự reset mỗi ngày. Khi triển khai, cần state trong Redis/DB, khóa ngân sách theo ngày thống nhất và thao tác kiểm tra/giữ ngân sách đủ an toàn khi có request đồng thời. Nếu thiết kế ngân sách tháng như ví dụ Exercise 4.4, có thể dùng khóa theo user/tháng và TTL phù hợp.

**Vì sao cần cả rate limit và cost guard?** Rate limit giới hạn tần suất request trong khoảng ngắn. Cost guard giới hạn chi phí tích lũy: request ít nhưng dài vẫn có thể tiêu nhiều token; nhiều request rẻ vẫn có thể làm quá tải server. Authentication xác định người được phép gọi API, còn hai lớp này kiểm soát mức sử dụng sau khi đã xác thực.

### Tự kiểm CP3

- [x] Giữ bằng chứng 401 do người học tự chạy.
- [x] Gọi thiếu/sai/đúng API key, có output 401/403/200.
- [x] Lấy JWT thật từ app mẫu và dùng token đó gọi `/ask`.
- [x] Chạy 20 request, quan sát 10 lần 200 và 10 lần 429.
- [x] Có output curl -i cho 401, 200, 429, token đã che.
- [x] Giải thích rate limit, cost guard và giới hạn của code mẫu.
- [x] Có AI log, giữ nguyên source và dừng server sau khi kiểm tra.

## Part 5: Scaling & Reliability (CP4)

CP4 đã chạy mẫu develop và stack production, kiểm tra health/readiness, gửi SIGTERM khi có request, chạy script stateless có sẵn và thêm hai thí nghiệm dừng một instance / dừng Redis. Giữ nguyên source Part 5.

- Ngày thực hiện: 2026-11-26 (UTC).
- Develop: `http://127.0.0.1:8000`. Production qua Nginx: `http://localhost:8080`.
- Project Compose riêng: `k5-day14-scaling`; stack gồm **3 agent + Redis + Nginx**, tổng cộng 5 container.
- Tổng hợp bằng chứng: [reports/cp4/results.json](reports/cp4/results.json).

### Exercise 5.1: Health check và readiness

Trong [develop/app.py](05-scaling-reliability/develop/app.py), lifespan giả lập khởi tạo rồi đặt `_is_ready=True`. `/health` trả thông tin uptime, phiên bản và memory; `/ready` kiểm tra cờ `_is_ready`. Số `in_flight_requests` bao gồm chính request probe đang được middleware xử lý, nên có thể là 1 khi gọi `/ready` mà không có request nghiệp vụ khác.

| Probe | Ý nghĩa | Lần chạy bình thường |
| --- | --- | --- |
| `/health` — liveness | Process còn hoạt động, có thể xử lý probe không? | Develop 200, production 200 |
| `/ready` — readiness | App đã khởi tạo và các phụ thuộc cần thiết có sẵn để phục vụ không? | Develop 200, production 200 |

Bằng chứng: [develop_health.http](reports/cp4/develop_health.http), [develop_ready.http](reports/cp4/develop_ready.http), [production_health.http](reports/cp4/production_health.http), [production_ready.http](reports/cp4/production_ready.http).

Trong bản production đang dùng Redis thật, đã thử dừng Redis rồi khởi động lại:

| Trạng thái | `/health` | `/ready` |
| --- | --- | --- |
| Redis hoạt động | 200, storage là Redis | 200 |
| Redis bị dừng | **200**, `status=degraded`, `redis_connected=false` | **503** |
| Redis khởi động lại | — (không đo lại) | **200** trở lại |

Bằng chứng: [redis_down_health.http](reports/cp4/redis_down_health.http), [redis_down_ready.http](reports/cp4/redis_down_ready.http), [redis_recovered_ready.http](reports/cp4/redis_recovered_ready.http). Process vẫn sống khi mất Redis nên liveness còn 200, nhưng app chưa sẵn sàng nhận tác vụ cần Redis nên readiness trả 503. Restart agent liên tục không sửa được một phụ thuộc Redis đang hỏng.

### Exercise 5.2: Graceful shutdown

Chạy `python app.py` trong `05-scaling-reliability/develop/`, gọi `/ask?question=Hello` thành công. Endpoint develop nhận câu hỏi bằng query parameter; không dùng JSON body cho endpoint này.

Thử shutdown: khởi tạo request `POST /ask?question=Long%20task`, sau đó đợi 0,05 giây và gửi **SIGTERM** đến đúng process app do lần thử tạo ra.

- Request vẫn trả **200**, curl exit code **0**.
- Process app thoát với exit code **0**.
- Log có `Graceful shutdown initiated...`, `Shutdown complete` và `Application shutdown complete`.
- Bằng chứng: [develop_ask_during_shutdown.http](reports/cp4/develop_ask_during_shutdown.http), [develop_agent.log](reports/cp4/develop_agent.log), [develop_results.json](reports/cp4/develop_results.json).

Uvicorn xử lý signal và kết thúc request đang chạy trước khi thực hiện lifespan shutdown. Lifespan đặt `_is_ready=False`, có bước chờ request và dọn tài nguyên. SIGKILL không cho app cơ hội chạy cleanup. Phép thử này xác nhận hành vi với request mock ngắn của bài mẫu, không bảo đảm cho mọi tác vụ dài.

### Exercise 5.3: Stateless design

Nếu history lưu bằng dict trong RAM thì mỗi instance có bản riêng. User chuyển từ instance A sang B sẽ không thấy history ở A; restart A cũng mất state của A.

Trong [production/app.py](05-scaling-reliability/production/app.py):

- `save_session()` serialize session thành JSON và dùng Redis `SETEX` với key `session:<session_id>`.
- `load_session()` đọc JSON từ Redis, nên instance nào cũng truy cập cùng session.
- Client gửi cùng `session_id` cho các lượt tiếp theo.
- TTL cấu hình là 3.600 giây và được làm mới khi lưu; TTL thực đo sau bài test là **3599 giây**.
- Mỗi lượt có message `user` và `assistant`; history giữ tối đa 20 message.

Cả ba instance đã được kiểm tra trực tiếp và đều báo `storage=redis`, `redis_connected=true`. Redis chứa đủ 10 message sau 5 lượt, độc lập với process agent. Xem [redis_session.json](reports/cp4/redis_session.json) và [redis_session_ttl.txt](reports/cp4/redis_session_ttl.txt).

### Exercise 5.4: Scale 3 instance và Nginx

Sơ đồ đã chạy:

```mermaid
flowchart LR
    Client[Client] -->|localhost:8080| Nginx[Nginx]
    Nginx --> A[Agent 1]
    Nginx --> B[Agent 2]
    Nginx --> C[Agent 3]
    A --> Redis[(Redis session store)]
    B --> Redis
    C --> Redis
```

Theo hướng dẫn, tạo `.env.local` trống được Git ignore trong `05-scaling-reliability/production/` và thử lệnh:

```bash
docker compose -p k5-day14-scaling up -d --build --scale agent=3
```

**Sự cố môi trường và cách đã xử lý:** lần build đầu bị Docker Hub trả 429 ở bước tra cứu tag `python:3.11-slim`. Giữ log tại [compose_up_initial_registry_429.log](reports/cp4/compose_up_initial_registry_429.log). Tạo bản sao Dockerfile chỉ bổ sung digest base Python slim đã dùng ở CP2; không đổi source hoặc Dockerfile mẫu. Digest được dùng là:

```text
sha256:61e01f72680f86a5279ad510818ab7b2ee9f049822589d4e34e33e044360356c
```

Bản sao có thể xem tại [Dockerfile.pinned-base](reports/cp4/Dockerfile.pinned-base). Build image tên mà Compose mong đợi rồi khởi động bằng image đã build, tránh tra cứu lại tag đang bị giới hạn:

```bash
# Từ gốc repo; lần chạy dùng bản Dockerfile tạm có cùng nội dung bản sao này
docker build --pull=false -f reports/cp4/Dockerfile.pinned-base \
  -t k5-day14-scaling-agent 05-scaling-reliability/production

cd 05-scaling-reliability/production
docker compose -p k5-day14-scaling up -d --no-build --pull never \
  --scale agent=3 --wait --wait-timeout 180
```

Build ghim digest thành công; xem [build_pinned_base.log](reports/cp4/build_pinned_base.log). Stack đã chạy đủ 5 container; cả 3 agent và Redis healthy, Nginx running. Xem [compose_ps.txt](reports/cp4/compose_ps.txt) và [compose_up.log](reports/cp4/compose_up.log).

Client gọi **`POST /chat` ở cổng 8080**. Nginx proxy đến upstream `agent:8000`; Docker DNS cung cấp địa chỉ các container agent. Mỗi response `/chat` có `served_by` để xác định instance; header `X-Served-By` cung cấp địa chỉ upstream. Đây là ba container agent riêng, mỗi container chạy một worker.

### Exercise 5.5: Chạy script stateless và kiểm tra failover

Đã chạy đúng script được cấp trong thư mục production:

```bash
python3 test_stateless.py
```

Script exit code **0**, tạo session `cc659c26-d031-458d-bbd6-bf29185f8b15`, gửi 5 câu hỏi tuần tự qua Nginx. Các instance thực sự phục vụ:

| Request | served_by |
| --- | --- |
| 1 | `instance-3d2370` |
| 2 | `instance-65dc1c` |
| 3 | `instance-3b7542` |
| 4 | `instance-3d2370` |
| 5 | `instance-65dc1c` |

Kết quả: **5 request qua 3 instance khác nhau**, history đủ **10 message** gồm 5 câu hỏi và 5 câu trả lời, đúng thứ tự user/assistant. Xem toàn bộ output [test_stateless.txt](reports/cp4/test_stateless.txt) và response kiểm tra độc lập [history_before_failover.http](reports/cp4/history_before_failover.http).

**Thí nghiệm failover riêng, ngoài script có sẵn:** script không tự kill container. Sau khi script xong, lần kiểm tra đã dừng instance `instance-3d2370` bằng `docker stop`. Gửi tiếp một câu hỏi với cùng session qua Nginx:

- Request trả **200**, được phục vụ bởi `instance-65dc1c`.
- History tăng từ **10 lên 12 message**.
- So sánh nội dung xác nhận toàn bộ 10 message ban đầu vẫn giữ nguyên.
- Bằng chứng: [stop_one_instance.txt](reports/cp4/stop_one_instance.txt), [chat_after_instance_stop.http](reports/cp4/chat_after_instance_stop.http), [history_after_failover.http](reports/cp4/history_after_failover.http).

Nginx có `proxy_next_upstream error timeout http_503` và tối đa 3 lần thử. Phép thử xác nhận request trong tình huống dừng instance có kiểm soát đã đi tới instance còn sống; đây không phải bảo đảm tự retry an toàn mọi POST nếu server trước đó đã xử lý một phần request.

Lần thử đầu có một probe tiếp theo bị timeout 60 giây: log Nginx ghi đang cố kết nối tới upstream của agent đã dừng. Địa chỉ upstream được cấu hình tĩnh và connect timeout chưa được rút ngắn, nên không thể suy ra mọi request sau một lần failover đều phản hồi nhanh. Giữ bằng chứng tại [initial_probe_timeout.json](reports/cp4/initial_probe_timeout.json) và [initial_compose_services.log](reports/cp4/initial_compose_services.log). Đã khôi phục agent sau phép thử failover rồi mới làm thí nghiệm Redis mất kết nối ở bảng Exercise 5.1, để tách hai nguyên nhân; xem [restore_instance.txt](reports/cp4/restore_instance.txt).

### Giới hạn cần hiểu của code mẫu

- Agent chỉ stateless khi thực sự dùng Redis. Mẫu có fallback RAM nếu Redis không kết nối được lúc import; trường hợp đó không phù hợp để scale. Lần chạy này xác nhận cả ba agent dùng Redis.
- Readiness production kiểm Redis nếu app đã bật chế độ Redis; khi fallback RAM từ đầu, `/ready` không thể hiện việc thiếu Redis theo cùng cách. Part 6 cần tuân thủ hợp đồng readiness chặt chẽ hơn.
- Các lượt test trong cùng session được gửi tuần tự. Code đang đọc/sửa/ghi cả JSON session, chưa bảo đảm không mất cập nhật khi nhiều request đồng thời cùng sửa một session.
- Giá trị `turn` trong response mẫu cộng thêm 1 sau khi câu hỏi đã vào history, nên không dùng trường đó để xác nhận số lượt; phép thử dùng history thật và số message.
- Redis chia sẻ state giữa agent, nhưng stack mẫu chưa cấu hình persistence/replica Redis. Kết quả giữ session khi dừng agent không đồng nghĩa với bảo đảm giữ dữ liệu khi xóa/recreate Redis.

### Dọn dẹp và tự kiểm CP4

Đã lưu log và bằng chứng trước khi chạy `docker compose -p k5-day14-scaling down -v`. Không còn container hay network của project. Image và build cache được giữ lại; xem [compose_down.log](reports/cp4/compose_down.log), [compose_services.log](reports/cp4/compose_services.log) và [stack_results.json](reports/cp4/stack_results.json).

- [x] Phân biệt liveness và readiness, có output bình thường và khi Redis mất kết nối.
- [x] Gửi SIGTERM khi có request; request 200, process exit 0.
- [x] Giải thích state trong RAM so với Redis.
- [x] Chạy 3 instance và script `test_stateless.py` có sẵn.
- [x] History đủ 10 message qua cả 3 instance; dừng một instance vẫn tiếp tục session được.
- [x] Có bằng chứng, mô tả cách xử lý Docker Hub 429, AI log và dọn tài nguyên.

## Part 6: Final Project (CP5)

### Kết quả hoàn thành

Đã hoàn thiện bản khung trực tiếp trong `06-lab-complete/`. Chạy **bản đầy đủ có Docker**, không dùng `--skip-docker` hoặc `--static-only` để kết luận:

```bash
cd 06-lab-complete
/tmp/lab14-cp5-venv/bin/python check_production_ready.py
```

Kết quả thực tế: **PASS 12/12 — 43/43 checks passed**, exit code 0. Output đầy đủ ở [production_readiness_full.log](reports/cp5/production_readiness_full.log); tổng hợp ở [results.json](reports/cp5/results.json).

`/tmp/lab14-cp5-venv` là môi trường Python riêng đã cài đúng `06-lab-complete/requirements.txt`, tách khỏi môi trường CP1–CP4. Nếu máy/môi trường tạm thay đổi, cần tạo môi trường Python và cài requirements trước khi chạy lại.

### Các phần đã triển khai và lý do

| Thành phần | Cách triển khai |
| --- | --- |
| [app/config.py](06-lab-complete/app/config.py) | Đọc env và `.env` local, không ghi đè env đã export. Kiểm tra port, rate limit, budget, giá token giả lập và timeout hợp lệ. Không hardcode key. |
| [app/auth.py](06-lab-complete/app/auth.py) | Header `X-API-Key`, `auto_error=False`, so sánh bằng `secrets.compare_digest`. Thiếu/sai key hoặc server chưa cấu hình key đều trả 401. |
| [app/redis_client.py](06-lab-complete/app/redis_client.py) | Tạo client lazy, không ping lúc import. Socket connect/read timeout mặc định 1 giây và không retry ngầm. App vẫn khởi động khi Redis không sẵn sàng. |
| [app/rate_limiter.py](06-lab-complete/app/rate_limiter.py) | Redis sorted set cho cửa sổ 60 giây. Lua thực hiện xóa request cũ, đếm và thêm request mới nguyên tử, dùng đồng hồ Redis để các worker nhất quán. Member UUID tránh trùng timestamp; key Redis chứa SHA-256 của API key, không chứa key gốc. Vượt giới hạn trả 429 kèm `Retry-After`. |
| [app/cost_guard.py](06-lab-complete/app/cost_guard.py) | Tổng chi phí toàn agent được lưu trong Redis theo ngày UTC. Dùng Decimal tính chi phí; transaction `INCRBYFLOAT` + `EXPIREAT` tránh mất cập nhật và hết hạn vào nửa đêm UTC. Hết budget trả 402. |
| [app/main.py](06-lab-complete/app/main.py) | `/health` độc lập Redis; `/ready` ping Redis và trả 503 nếu chưa sẵn sàng. `/ask` nối auth → rate limit → budget → mock LLM → ghi chi phí. Input rỗng/không hợp lệ trả 422, lỗi dependency trả 503, lỗi LLM trả 502; không trả stack trace trong response. |
| JSON logging | Logger riêng với formatter `json.dumps()` cho toàn record, escape đúng dấu nháy/newline; log thời gian, event, route, status và thời gian xử lý. Không log key hoặc toàn bộ câu hỏi. |
| Graceful shutdown | Uvicorn xử lý SIGTERM, chờ request đang chạy rồi gọi lifespan để đóng Redis client. Không ghi đè signal handler của Uvicorn. |
| [Dockerfile](06-lab-complete/Dockerfile) | Hai stage Python slim ghim digest; builder cài dependencies vào `/opt/venv`, runtime chỉ copy kết quả và source cần thiết. User `appuser`, HEALTHCHECK theo `PORT`, exec Uvicorn PID 1 với 2 worker. |
| [docker-compose.yml](06-lab-complete/docker-compose.yml) | Agent + Redis, `.env` không bắt buộc, `REDIS_URL` nội bộ, `depends_on` health check. Redis dùng volume và AOF. Project mặc định `k5-day14-final` tránh nhầm với bài trước. |
| [.dockerignore](06-lab-complete/.dockerignore) | Loại secrets, Python cache, virtualenv, Git, script chấm, tài liệu và Part 7 khỏi image. |
| Deploy config | [railway.toml](06-lab-complete/railway.toml) và [render.yaml](06-lab-complete/render.yaml) có health check `/health`; không đặt secret thật trong config. App nghe theo `PORT`. |

Biến bắt buộc và tùy chọn được liệt kê tại [.env.example](06-lab-complete/.env.example). API key để trống có chủ đích: trước khi gọi `/ask`, người chạy phải đặt key riêng. Không cần API key OpenRouter/Gemini/OpenAI vì bài vẫn dùng mock LLM.

### Checklist Deliverable — output nguyên bản

```text
📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

Script xác nhận rate limit 5/phút khi ghi đè bằng env, giữ state sau restart, `/ready` 503 khi Redis không kết nối, cost guard trả 402 với budget rất nhỏ và log JSON hợp lệ. Ngân sách là tổng dùng chung toàn agent nên khi script đổi sang mức budget rất nhỏ, chi phí các request trước trong cùng Redis/ngày có thể đã đủ để bị chặn ngay.

Docker trong script build thành công, container chạy khi không có Redis, và `docker stop` thoát mã **0** sau **1,6 giây**. Graceful shutdown lúc có request cũng giữ response 200, process exit 0.

### Kiểm tra tích hợp bổ sung: Compose, input và request đồng thời

Chạy Compose với key ngẫu nhiên chỉ có trong environment của tiến trình kiểm tra, cổng **39707** thay cho 8000, `ENVIRONMENT=staging`. Docker health check vẫn thành công trên cổng này. Bằng chứng: [compose_up.log](reports/cp5/compose_up.log), [compose_ps.txt](reports/cp5/compose_ps.txt), [compose_health.http](reports/cp5/compose_health.http), [compose_ready.http](reports/cp5/compose_ready.http).

| Kiểm tra | Kết quả thực đo |
| --- | --- |
| Thiếu key | 401 — [missing_key.http](reports/cp5/missing_key.http) |
| Sai key | 401 — [invalid_key.http](reports/cp5/invalid_key.http) |
| Câu hỏi rỗng / chỉ có khoảng trắng | 422 — [empty_question.http](reports/cp5/empty_question.http), [blank_question.http](reports/cp5/blank_question.http) |
| Câu hỏi dài hơn 2.000 ký tự | 422 — [long_question.http](reports/cp5/long_question.http) |
| JSON sai cú pháp | 422 — [malformed_json.http](reports/cp5/malformed_json.http) |
| 20 request đồng thời, cùng API key, giới hạn 10/phút, 2 worker | **10 lần 200, 10 lần 429**; Redis có đúng 10 member trong cửa sổ |
| Restart container agent rồi gọi lại trong cùng cửa sổ | Vẫn **429**, state còn trong Redis — [rate_limit_after_restart.http](reports/cp5/rate_limit_after_restart.http) |

Response mẫu của phép thử đồng thời: [concurrent_success.http](reports/cp5/concurrent_success.http), [concurrent_limited.http](reports/cp5/concurrent_limited.http). Thông tin hai worker ở [container_processes.txt](reports/cp5/container_processes.txt), user non-root ở [container_identity.txt](reports/cp5/container_identity.txt). Có **38 dòng log JSON hợp lệ** trong lần kiểm tra Compose; xem [compose_services.log](reports/cp5/compose_services.log). Các kết quả và mã HTTP được lưu tại [integration_results.json](reports/cp5/integration_results.json).

### Kích thước image và cách đọc số đo

Image Compose cũng được đo, không suy ra từ kích thước của bài trước:

| Số đo Docker báo | Byte | MB thập phân |
| --- | ---: | ---: |
| Disk usage | 286274321 | 286.27 |
| Content size | 66559562 | 66.56 |

Xem [docker_images.txt](reports/cp5/docker_images.txt). Trên Docker Engine của máy này, `docker image inspect .Size` khớp content size; script chấm chia số đó cho 1024² rồi hiển thị làm tròn là 63 MB. Disk usage thực đo khoảng 286 MB cũng thấp hơn yêu cầu 500 MB. Không trộn hai loại số đo hoặc cộng layer dùng chung để suy ra dung lượng riêng trên ổ đĩa.

### Chạy lại và phần việc CP6

Để chạy local bằng Compose, từ `06-lab-complete/`:

```bash
cp -n .env.example .env
# Mở .env và đặt AGENT_API_KEY bằng key riêng của agent.
docker compose -p k5-day14-final up -d --build
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

Gọi `/ask` bằng JSON và header `X-API-Key` khớp key đã cấu hình. Dừng bằng `docker compose -p k5-day14-final down`; chỉ thêm `-v` nếu muốn xóa cả dữ liệu Redis của project.

**Chưa deploy cloud ở CP5.** Tiêu chí “Public URL ready” tại đây xác nhận cấu hình sẵn sàng; URL public, Redis cloud, biến môi trường nền tảng, `DEPLOYMENT.md` và ảnh triển khai sẽ làm ở CP6. Không có URL hay ảnh deploy được giả lập trong phần này.

**Phạm vi cost guard:** hiện kiểm tra budget trước khi gọi LLM và ghi chi phí sau khi trả lời. Cộng dồn là nguyên tử, nhưng chưa có cơ chế giữ chỗ ngân sách cho request đang chạy; khi thay mock bằng LLM tính phí thật và chạy đồng thời, muốn giữ trần chi tiêu chặt cần thêm reservation/settlement. Các token và chi phí trong bài này đều là giả lập.

### Tính toàn vẹn và dọn tài nguyên

- `check_production_ready.py` và golden dataset giữ nguyên byte, xác nhận bằng [protected_files_sha256.json](reports/cp5/protected_files_sha256.json).
- Source/config của bản triển khai có snapshot hash tại [implementation_sha256.json](reports/cp5/implementation_sha256.json).
- Script chấm đã tự dọn tài nguyên tạm. Project Compose kiểm tra cũng được dọn bằng `down -v`, không còn container hoặc volume của lần thử; giữ image/build cache. Xem [compose_down.log](reports/cp5/compose_down.log).
- Không ghi API key thật, key thử hoặc token vào source/bằng chứng.

## Part 7: Benchmark & Observability (CP7–CP8)

Số liệu đầy đủ, ảnh và phân tích được ghi trong [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md). JSON gốc ở `reports/` và `develop/reports/`; CSV Locust ở `benchmark-results/` và `production/benchmark-results/` của Part 7.

### Exercise 7.1: Metrics và cardinality

- Counter: `http_requests_total{method="POST",route="/ask",status="200"}` đếm request; chỉ tăng cho tới khi process restart.
- Gauge: `agent_in_flight_requests` tăng khi nhận request, giảm khi hoàn tất.
- Histogram: `http_request_duration_seconds_bucket` phân bố latency. Metric mới `agent_question_length_chars` có buckets 20, 50, 100, 200, 500, 1000, 2000 ký tự; observe trước khi gọi LLM để đếm cả request gặp lỗi upstream.
- Dùng `route.path` giữ nhãn ở template như `/ask`; URL không khớp dùng `unmatched`. Nếu dùng URL thật, bot quét hàng nghìn đường dẫn tạo hàng nghìn series, nhân thêm số status/method/instance và tốn RAM Prometheus. Nội dung câu hỏi và request_id chỉ nên vào log/trace, không làm label metric.
- Bằng chứng histogram: `reports/cp7/metrics_slow_*.prom`; mỗi run có count 301, gồm 300 request đo và một warm-up.

### Exercise 7.2–7.3: SLO, eval và quality gate

Bảy lượt tải đều 300 request, giữ mặc định lỗi 1%, model nhỏ; bốn concurrency 1/10/50/100 và ba tỷ lệ slow 0/3/10% với concurrency 20. Lượt c100 và slow=10% FAIL p95; báo cáo giữ nguyên kết quả, không chạy lại để chọn số đẹp.

Eval tắt lỗi/slow ngẫu nhiên để tách chất lượng khỏi fault injection: v1 1/23, v2 21/23; sau bổ sung KB về JWT và HPA, v2 23/23, không regression. Golden dataset và script chấm Part 6 giữ nguyên SHA-256. Đồng bộ KB vào bản production để hai bản có cùng kiến thức.

[.github/workflows/eval.yml](.github/workflows/eval.yml) khởi động v2, đợi readiness, chạy `run_eval.py --min-accuracy 0.85 --baseline reports/eval_v2.json`. Exit 1 làm job fail khi accuracy thấp hoặc một câu baseline đúng trở thành sai. Lệnh thử hạ về v1 so với v2 thực sự exit 1, 20 regression: `reports/cp7/eval_regression_v1.json`. Workflow đã được tạo; chưa có kết quả chạy trên GitHub Actions. Eval cuối chạy local với ngưỡng nghiêm hơn 1.0 đã PASS.

### Exercise 7.4–7.7: Dashboard, tracing và chaos

- Stack local dùng project `k5-day14-observability`; Locust web 30 users/ramp 5 trên hai instance. Snapshot p95 khoảng 293.286 ms, avg 231.673 ms; traffic hai instance gần cân bằng (9.294 và 9.718 req/s). Input 1469.783 tokens/s lớn hơn output 770.067 vì system prompt và RAG context. `/metrics` qua Nginx trả 404, scrape nội bộ vẫn hoạt động.
- Hai lượt Locust headless 100 users/ramp 10/2 phút có đúng 1 và 3 replica: p95 `/ask` 780→240 ms, RPS 59.71→61.61; p99 cùng 1700 ms. Dùng `run --no-deps` vì lệnh `run` mặc định có thể tự trả dependencies về hai replica; lượt sai cấu hình đã loại khỏi bảng và lưu riêng.
- Bốn ảnh CP8 ở `screenshots/`; trace chậm và lỗi đã đối chiếu đúng `trace_id` với JSON log, số ms/% và log nguyên bản trong `BENCHMARK_REPORT.md`.
- Thực hiện A (error 20%) và B (slow 30%, tiếp tục giữ error 20%); lưu thời gian thật tới firing, chụp hai alert cùng firing, promtool fixture nguyên bản SUCCESS. Không sửa threshold/`for`.
- Đổi sang v1 có thể giảm chất lượng dù HTTP 200/latency tốt; dùng golden eval và quality gate trước deploy, sampled semantic eval/grounding và feedback sau deploy. Chi tiết và giới hạn ở mục 4.2 của báo cáo.

## AI log

**Công cụ mình sử dụng:** Codex, ngày 26/11/2026 (UTC).

Mình dùng AI để đọc yêu cầu, giải thích khái niệm, hỗ trợ sửa code và thực hiện các checkpoint trong workspace. Codex cũng chạy lệnh kiểm thử, lưu bằng chứng và hỗ trợ soạn báo cáo. Các prompt dưới đây được trích từ cuộc trao đổi thực tế; thao tác mình trực tiếp thực hiện được ghi riêng. Mình chưa bổ sung kết quả tự chạy lại độc lập cho những phép thử do Codex thực hiện.

### CP1 — Localhost và production

**Prompt mình gửi:**

> Đọc file readme.md checkpoint.md code_lab.md hướng dẫn mình từng bước hoàn thành dự án này , bạn cần mình cung cấp thêm dữ liệu gì không

> CP0 mình đã kiêm tra môi trường xong bạn chạy cho mình CP1

- **Mình đã làm:** kiểm tra môi trường CP0 và báo hoàn tất để chuyển sang CP1.
- **AI hỗ trợ:** đọc source và tài liệu, chỉ ra anti-pattern, cài dependencies trong môi trường tạm, chạy hai app, gọi HTTP và thử SIGTERM; soạn phần trả lời Part 1.
- **Kết quả do AI kiểm thử:** 9 request có status đúng mong đợi; request đang xử lý khi shutdown vẫn trả 200, process thoát exit 0. Code mẫu Part 1 được giữ nguyên.
- **Bằng chứng:** `reports/cp1/`. Mình cần tự đọc lại khác biệt query/JSON, config qua environment, health/readiness và graceful shutdown.

### CP2 — Docker

**Prompt mình gửi:**

> Chạy CP2 cho mình

- **AI hỗ trợ:** đọc Dockerfile, Compose và Nginx; build hai image, đo dung lượng, chạy container và stack, lưu output để điền Part 2. Code mẫu được giữ nguyên.
- **Kết quả do AI kiểm thử:** 10 request có status đúng mong đợi; kiểm tra non-root, Redis PONG và Nginx; stack chạy đủ bốn service rồi được dọn.
- **Bằng chứng:** `reports/cp2/`. Mình cần tự giải thích build context, layer cache, multi-stage build, CMD/ENTRYPOINT và đường đi client → Nginx → agent.

### CP3 — API key, JWT và rate limit

**Prompt mình gửi:**

> Với CP3 mình nên làm gì có cần API key không nếu cần thì lấy ở đâu

> Bạn hướng dẫn mình từng bước để làm CP3 đi nhé

> hoàn thành Cp3 giúp mình

Mình cũng hỏi liệu key OpenRouter hoặc Gemini có dùng thay key demo của agent được không và gửi kết quả curl nhận HTTP 401.

- **Mình đã làm:** cài requirements Part 4, chạy bản develop với key demo, mở endpoint gốc và gọi `/ask` thiếu key. Mình gửi output 401 và ảnh trình duyệt để AI kiểm tra tiếp.
- **AI hỗ trợ:** giải thích key xác thực vào agent khác key gọi nhà cung cấp LLM; hướng dẫn các terminal, chạy những trường hợp kiểm thử còn lại và soạn Part 4.
- **Kết quả do AI kiểm thử:** lưu 12 HTTP response; vòng lặp 20 request có 10 lần 200 và 10 lần 429; kiểm tra hai nhánh cost guard bằng usage giả lập có kiểm soát. Không gọi LLM thật và không lưu nguyên key/token vào bài.
- **Bằng chứng:** `reports/cp3/`. Mình cần tự giải thích 401/403/429, luồng JWT, cửa sổ rate limit và hạn chế của state trong RAM khi scale.

### CP4 — Scaling và reliability

**Prompt mình gửi:**

> Tiếp tục CP4

- **AI hỗ trợ:** chạy health/readiness và SIGTERM, build stack ba agent, chạy script stateless; thử dừng một instance và Redis để quan sát failover. Bổ sung Part 5 và bằng chứng, giữ nguyên code mẫu; dùng bản sao Dockerfile ghim base digest để xử lý lỗi Docker Hub 429.
- **Kết quả do AI kiểm thử:** request khi shutdown trả 200; các lượt qua nhiều instance giữ đủ history; Redis dừng thì `/health` trả 200, `/ready` trả 503; Redis chạy lại thì ready trở về 200.
- **Bằng chứng:** `reports/cp4/`. Mình cần tự đối chiếu `served_by` và history, giải thích liveness/readiness và vai trò Redis khi scale ngang.

### CP5 — Final Project

**Prompt mình gửi:**

> Tiếp CP5

- **AI hỗ trợ:** hoàn thiện code Part 6 gồm config, auth, Redis client, rate limiter dùng Lua, cost guard theo ngày UTC, validation/error handling, JSON logging, lifecycle; bổ sung Dockerfile/Compose và cấu hình Railway/Render. Codex cũng hỗ trợ viết phần giải thích thiết kế trong báo cáo.
- **Kết quả do AI kiểm thử:** static checks 28/28; script nguyên bản chạy đầy đủ đạt **PASS 12/12**, **43/43 checks**. Thử request đồng thời, input lỗi, restart agent, logging và non-root; kết quả được lưu trong `reports/cp5/`.
- **Tính toàn vẹn:** giữ nguyên script chấm và golden dataset, đối chiếu SHA-256. Không dùng API key LLM thật hoặc lưu secret thử nghiệm vào repo.
- **Mình cần tự kiểm tra:** đọc các module đã được AI sửa, chạy lại script chấm và giải thích Lua atomicity, state dùng chung, budget UTC, PID 1 và shutdown trước khi trình bày bài.

### CP6 — Triển khai Railway

**Prompt mình gửi:**

> Lầm tiếp cho CP6 nếu cần setup cung cấp thêm gì thì bạn nói nhé

> tài khoảng này là gì có thể tạo ở đâu trang nào miễn phí

> Cần chụp những ảnh gì

- **Mình đã làm:** vào Railway bằng tài khoản của mình, xác nhận đăng nhập CLI, mở dashboard và gửi ảnh trạng thái các service. Sau đó mình chụp/tải ảnh dashboard và lưu trong Downloads để bổ sung vào bài.
- **AI hỗ trợ:** chuẩn bị CLI, tạo project/Redis/agent, đặt biến môi trường và key, upload code CP5, tạo domain; xử lý lỗi upload từ Windows mount bằng staging source trên Linux giữ nguyên hash. AI tạo script kiểm tra public URL và soạn `DEPLOYMENT.md`.
- **Kết quả do AI kiểm thử:** agent và Redis deploy thành công; bốn trường hợp public HTTP đạt **200/200/401/200**. Bằng chứng ở `reports/cp6/` và ba ảnh `dashboard.png`, `running.png`, `test.png` trong `screenshots/`.
- **Lưu ý:** ảnh `test.png` là trang báo cáo được render từ HTTP checks thật; ảnh `dashboard.png` do mình cung cấp là UI Railway thật. Không nâng cấp gói hoặc lưu key/token cloud vào repo.

### CP7 — Load test và eval

**Prompt mình gửi:**

> Tiếp CP7 Và CP8

- **AI hỗ trợ:** thêm histogram độ dài câu hỏi, chạy bảy lượt load test, mỗi lượt 300 request; chạy eval v1/v2, bổ sung kiến thức JWT và HPA vào KB rồi đồng bộ sang production. AI tạo workflow quality gate và điền bảng số đo trong `BENCHMARK_REPORT.md`.
- **Kết quả do AI kiểm thử:** v1 đúng 1/23 câu, v2 ban đầu 21/23; sau sửa KB đạt **23/23**, không regression. Kiểm thử hạ về v1 phát hiện 20 regression và exit 1. Lượt concurrency 100 và slow rate 10% vượt SLO; vẫn giữ nguyên kết quả trong báo cáo.
- **Bằng chứng:** 10 JSON trong `reports/` và `develop/reports/`, log chạy trong `reports/cp7/`. Workflow đã tạo và kiểm tra YAML, chưa có kết quả chạy GitHub Actions.
- **Mình cần tự kiểm tra:** đọc hai entry KB đã sửa và giải thích p95/p99, cost/câu đúng, cách exit code chặn regression. Golden dataset và script chấm giữ nguyên.

### CP8 — Observability, tracing và alert

**Prompt mình gửi:**

> Tiếp CP7 Và CP8

- **AI hỗ trợ:** sửa đường dẫn Python user-site trong Dockerfile Part 7, build/chạy stack giám sát; chạy Locust headless 100 users/2 phút với 1 và 3 instance, tạo tải web 30 users; đọc PromQL, tìm trace, đối chiếu log và chụp UI Grafana/Jaeger/Prometheus.
- **Kết quả do AI kiểm thử:** p95 `/ask` giảm từ 780 xuống 240 ms khi scale 1→3 instance. Thí nghiệm lỗi upstream 20% và slow rate 30% làm hai alert cùng firing, với thời gian đo tương ứng 87.676 và 148.888 giây; promtool fixture nguyên bản SUCCESS.
- **Xử lý phép đo sai:** lượt đầu Compose tự tạo thêm replica; AI dừng và lưu riêng, bổ sung `run --no-deps`, xác nhận số replica trước các lượt hợp lệ. Số đo sai cấu hình không dùng trong bảng.
- **Bằng chứng:** `reports/cp8/`, `benchmark-results/` và bốn ảnh CP8 trong `screenshots/`. Dữ liệu dùng mock LLM; cost là mô phỏng. Kiểm tra đối chiếu artefact đạt 71/71; stack local đã được dọn, code CP5 và các file bảo vệ giữ nguyên hash.
- **Mình cần tự kiểm tra:** xem bốn ảnh, giải thích span LLM, trace_id, thời gian `for` của alert và giới hạn của keyword eval. Các phép thử tự động ở phần này do Codex thực hiện.

### Bổ sung ảnh dashboard và hoàn thiện bộ nộp

**Prompt mình gửi:**

> mình đã tải ảnh và lưu ở Downloads tên `dashboard` bạn kiểm tra và lấy giúp mình nhé

- **Mình đã làm:** chụp/tải ảnh Railway và lưu `dashboard.png` trong Downloads.
- **AI hỗ trợ:** mở kiểm tra ảnh có agent và Redis Online, chép nguyên file vào `screenshots/dashboard.png`, đối chiếu SHA-256 nguồn/đích và cập nhật báo cáo; không chỉnh sửa nội dung ảnh.
- **Trạng thái bộ file:** đã có đủ ba báo cáo, 10 JSON load/eval, CSV scaling 1/3 instance và bảy ảnh yêu cầu. Chưa commit/push GitHub hoặc nộp LMS trong phiên hỗ trợ này.

### Biên tập AI log

Mình yêu cầu trình bày nhật ký theo các prompt đã trao đổi và viết ở ngôi thứ nhất cho tự nhiên hơn. Codex hỗ trợ biên tập mục này; các kết quả thực nghiệm và phần việc AI đã thực hiện được giữ đúng với bằng chứng đã lưu.
