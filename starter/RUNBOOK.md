# RUNBOOK — Pipeline đối soát FinRecon

Người trực (on-call) mở mục tương ứng với tên alert. Nguyên tắc: **ổn định trước, tìm nguyên nhân sau**;
không sửa tay file nguồn; mọi quyết định ghi vào kênh sự cố.

## pipeline-failed
1. `python -m finrecon logs logs/pipeline.log` → xem `first_error`.
2. Lỗi `SchemaDriftError` → so header file với `finrecon/etl/extract.py::CONTRACTS`; liên hệ chủ nguồn dữ liệu.
3. Lỗi `QualityGateError` → `output/dq_report.json` xem rule nào fail (xem mục dq-score-low).
4. Warehouse cũ vẫn nguyên vẹn (atomic load). Thông báo Tài chính: số liệu đang là của lần chạy thành công gần nhất.
5. Thu thập bằng chứng vào `incidents/<tên>/`, chạy `python -m finrecon rca incidents/<tên>`; **xác minh** từng `next_check`.

## dq-score-low
1. `python -m finrecon dq` để xem rule fail và số dòng vi phạm.
2. Rule mức `error` chặn publish là đúng thiết kế — không nới threshold để "cho qua".
3. Nếu rule sai (false positive) → sửa rule qua Pull Request, có người review.

## quarantine-spike
1. `SELECT reason, COUNT(*) FROM quarantine_transactions GROUP BY reason`.
2. Một reason tăng đột biến (vd `amount_not_integer`) thường do hệ thống nguồn đổi định dạng → báo đội nguồn.

## missing-in-bank
1. Kiểm tra file settlement mới nhất đã về chưa, `MAX(settle_date)` trong `stg_settlements`.
2. Nếu file về trễ: chờ file, chạy lại pipeline (idempotent). Không đánh dấu giao dịch là thất bại.

## volume-anomaly
1. So số dòng từng nguồn với 7 lần chạy trước (`output/metrics_history.jsonl`).
2. Giảm mạnh: thiếu file / lọc sai. Tăng mạnh: file bị gửi trùng.

## slow-run
1. `python -m finrecon perf` và `EXPLAIN QUERY PLAN` các query nặng; kiểm tra index.
2. Mọi tối ưu phải chứng minh **kết quả không đổi**.
