# FinRecon — STARTER (khung source cho học viên)

Đây là khung dự án: các hàm có `TODO (Buổi N)` cần bạn hoàn thiện, dùng prompt trong `prompts_repo/` (thư mục cạnh `starter/`) và trợ lý AI bạn chọn. Test đi kèm cho biết khi nào xong:

```bash
python -m pytest tests/test_b02_pipeline.py -q   # thay số buổi
```

Nếu pipeline Buổi 2 chưa chạy được, test tự dùng `checkpoints/finrecon.db` để bạn vẫn làm được các buổi sau.

---

# FinRecon — Nền tảng đối soát thanh toán có AI hỗ trợ

Dự án xuyên suốt **Module 4: AI-Native Data Engineering** (BK Fintech). Bối cảnh: cổng thanh toán **BKPay**
nhận giao dịch từ ~20 merchant; mỗi sáng ngân hàng đối tác gửi file quyết toán (settlement). Data team phải:

1. tính doanh thu từng merchant theo ngày (giờ Việt Nam),
2. đối soát giao dịch gateway với file ngân hàng (khớp / lệch tiền / thiếu / thừa),
3. bảo đảm chất lượng dữ liệu, phát hiện sự cố sớm và báo cáo cho bộ phận Tài chính.

Mỗi buổi học xây thêm một phần, **dùng AI để làm nhanh hơn nhưng luôn có lớp kiểm chứng**.

```
data/raw/*.csv ──► extract (contract) ──► transform (clean, dedup, UTC→VN) ──► quality gate ──► load (atomic)
                                                         │                                         │
                                               quarantine + log JSON                    SQLite warehouse
                                                                                              │
   SQL Agent ◄── guard read-only ◄───────────────────────────────────────────────────────────┤
   Validation / Documentation Agent, Orchestrator (Human-in-the-loop, audit) ◄───────────────┤
   Log analysis · RCA · Monitoring · Perf · Postmortem ◄── logs/, metrics_history ◄──────────┘
```

## Cài đặt (5 phút)

```bash
cd starter
python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows PowerShell; macOS/Linux: source .venv/bin/activate
$env:PYTHONIOENCODING="utf-8"   # Windows PowerShell: hiển thị đúng tiếng Việt
python -m pip install -r requirements.txt
python -m finrecon seed      # sinh dữ liệu giả lập (seed cố định = mọi người cùng dữ liệu)
python -m finrecon run       # chạy pipeline
python -m pytest -q          # 64 test, ~15 giây
```

Kết quả chuẩn sau `run`: `stg_transactions=2782`, `quarantine=12`, `MATCHED=2377`, `AMOUNT_MISMATCH=8`,
`MISSING_IN_BANK=12`, `ORPHAN_IN_BANK=5`, DQ score 100.

## Chế độ LLM

| Chế độ | Khi nào dùng | Cấu hình |
|---|---|---|
| `mock` (mặc định) | Trên lớp, CI, không có mạng | không cần gì; trả lời mẫu trong `fixtures/mock_llm.yaml` |
| `openai_compat` + Ollama | Thực hành với model thật, miễn phí, dữ liệu không rời máy | `ollama pull qwen2.5-coder:7b`, đặt biến như `.env.example` |
| `openai_compat` + Gemini/OpenAI | Model mạnh hơn | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` |

PowerShell: `$env:FINRECON_LLM="openai_compat"; $env:LLM_MODEL="qwen2.5-coder:7b"`.
Bash: `export FINRECON_LLM=openai_compat LLM_MODEL=qwen2.5-coder:7b`.
Mọi lời gọi LLM được ghi vào `output/llm_calls.jsonl` (model, hash prompt, độ trễ, token).

> Mock **không đánh giá năng lực model**: nó minh hoạ luồng xử lý và các lớp kiểm soát. Một số câu trả lời mẫu
> cố ý sai (SQL sai cột, code sai mẫu số, rule không hợp lệ, cột bịa, giả thuyết bịa bằng chứng) để thấy
> self-correction, static check, validation và grounding hoạt động.

## Lệnh theo buổi

| Buổi | Lệnh | Bạn sẽ thấy |
|---|---|---|
| 1 | `python -m finrecon sql sql/q02_top_merchants_net.sql` | SQL nghiệp vụ chạy read-only |
| 1 | `python -m finrecon prompts render sql.review sql=@sql/review/bad_daily_revenue.sql` | prompt hoàn chỉnh để dán vào ChatGPT/Claude/Gemini |
| 2 | `python -m finrecon run` · `python spark_jobs/daily_revenue_spark.py` · `dags/` | ETL, PySpark, Airflow DAG |
| 3 | `python -m finrecon ask "Doanh thu theo ngành hàng"` | SQL Agent tự sửa lỗi (2 bước) |
| 3 | `python -m finrecon ask "Số điện thoại 10 khách chi tiêu nhiều nhất"` | Guard chặn PII → yêu cầu phê duyệt |
| 3 | `python -m finrecon etl-agent specs/refund_rate.yaml` | ETL agent: sinh code → test fail → sửa → chờ review |
| 4 | `python -m finrecon suggest-rules` · `catalog` · `plan "..."` · `workflow` | Validation/Doc agent, planner, workflow Human + Agent |
| 4 | `python -m finrecon approvals` · `show <id>` · `approve <id> --reviewer <tên> --digest <hash>` · `publish <id>` | Phê duyệt theo digest |
| 5 | `python -m finrecon profile transactions` · `dq` | Profiling, rule engine YAML |
| 6 | `python -m finrecon drill schema_drift` · `logs <file>` · `rca incidents/schema_drift` · `monitor` · `perf` · `postmortem incidents/schema_drift` | DataOps với AI |
| 7 | `python -m finrecon prompts list` · `lint` · `eval` | Prompt Library có version + eval |
| 8 | `.github/workflows/ci.yml` | CI: lint, test, quality gate, prompt eval |

Drill có sẵn: `schema_drift`, `late_settlement`, `duplicate_resend`, `amount_format`.

## Cấu trúc

| Thư mục | Nội dung | Buổi |
|---|---|---|
| `finrecon/data_gen.py` | Sinh dữ liệu giả lập + lỗi cấy sẵn (`data/raw/_injected_issues.json`) | 1 |
| `sql/` | 7 query nghiệp vụ, `review/` (query lỗi để review), `perf/` (chậm vs nhanh) | 1, 6 |
| `finrecon/etl/` | extract (contract) · transform · load (atomic) · pipeline | 2 |
| `spark_jobs/`, `dags/` | PySpark job, Airflow DAG (TaskFlow) | 2 |
| `legacy/legacy_etl.py`, `checklists/` | Code cũ cố ý có lỗi để AI review/refactor | 2 |
| `finrecon/agents/` | guard, tools, SQL agent, ETL agent, validation, documentation, orchestrator, governance | 3–4 |
| `specs/` | Spec cho ETL Development Agent | 3 |
| `finrecon/quality/`, `quality_rules/` | Profiler, rule engine, rule đã duyệt / đề xuất | 5 |
| `finrecon/ops/`, `ops_config/`, `fixtures/logs/` | Log analysis, RCA, monitor, perf, postmortem, drills | 6 |
| `prompt_library/`, `finrecon/prompt_lib.py`, `prompt_eval.py` | Prompt Library cho Data Team | 7 |
| `.github/workflows/ci.yml`, `RUNBOOK.md` | CI và vận hành | 8 |

## Quy tắc an toàn khi dùng AI trong dự án

- Không đưa dữ liệu thật, khoá API, file `.env` vào prompt hay commit.
- Agent chỉ đọc qua `guard` (read-only, chặn PII, giới hạn dòng/thời gian).
- Hành động ghi / publish / đọc PII cần người duyệt đúng **digest**; người yêu cầu không tự duyệt.
- Code do AI sinh phải qua static check + test có oracle do **người** viết.
- Giả thuyết RCA phải trích dẫn bằng chứng tồn tại; số liệu trong tài liệu do code tính, không do LLM viết.
