-- Chậm: correlated subquery chạy lại cho TỪNG khách hàng (N lần quét bảng giao dịch).
SELECT c.customer_id,
       (SELECT COUNT(*) FROM stg_transactions t
         WHERE t.customer_id = c.customer_id AND t.status = 'SUCCESS') AS success_txn,
       (SELECT SUM(amount_vnd) FROM stg_transactions t
         WHERE t.customer_id = c.customer_id AND t.status = 'SUCCESS') AS spend_vnd,
       (SELECT MAX(txn_time_utc) FROM stg_transactions t
         WHERE t.customer_id = c.customer_id AND t.status = 'SUCCESS') AS last_txn_utc
FROM dim_customers c
WHERE (SELECT COUNT(*) FROM stg_transactions t
        WHERE t.customer_id = c.customer_id AND t.status = 'SUCCESS') > 0
ORDER BY spend_vnd DESC, c.customer_id;
