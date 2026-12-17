-- Query do một bạn junior viết (hoặc AI sinh lần đầu). Dùng để luyện "AI Explain & Review".
-- Yêu cầu nghiệp vụ: doanh thu thuần theo ngày (giờ Việt Nam) của các merchant ACTIVE.
SELECT substr(t.txn_time_utc, 1, 10) AS day,
       SUM(t.amount_vnd) - SUM(t.amount_vnd * m.fee_rate_bps / 10000.0) AS net_revenue
FROM stg_transactions t, dim_merchants m
WHERE t.merchant_id = m.merchant_id
  AND m.status = 'ACTIVE'
GROUP BY day
ORDER BY day;
