-- Business question: Doanh thu thuần theo ngày (giờ Việt Nam) của các merchant ACTIVE (phiên bản đã sửa).
SELECT 
    t.business_date AS day, 
    SUM(t.amount_vnd - t.amount_vnd * m.fee_rate_bps / 10000) AS net_revenue 
FROM stg_transactions AS t 
INNER JOIN dim_merchants AS m 
    ON m.merchant_id = t.merchant_id 
WHERE t.status = 'SUCCESS' 
  AND m.status = 'ACTIVE' 
GROUP BY t.business_date 
ORDER BY t.business_date;