-- Business question: GMV (tổng tiền giao dịch THÀNH CÔNG) và số giao dịch thành công theo ngày.
-- Grain: 1 dòng / business_date (ngày giờ Việt Nam).
-- Giả định: chỉ tính status = 'SUCCESS'; tiền VND nguyên.
SELECT business_date,
       COUNT(*)        AS success_txn,
       SUM(amount_vnd) AS gmv_vnd
FROM stg_transactions
WHERE status = 'SUCCESS'
GROUP BY business_date
ORDER BY business_date;
