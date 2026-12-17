-- Business question: Top 5 merchant theo doanh thu thuần (net) tuần 01-07/11/2026.
-- Grain: 1 dòng / merchant. Nguồn: mart đã tổng hợp sẵn (không tính lại từ stg).
-- TODO (Buổi 1): viết SQL bằng prompt sql.generate (P1.2), rồi review (P1.3).
SELECT r.merchant_id AS merchant_id, m.merchant_name AS merchant_name, m.category AS category, SUM(r.success_count) AS total_success_count, SUM(r.net_vnd) AS net_vnd 
FROM mart_daily_merchant_revenue AS r 
INNER JOIN dim_merchants AS m 
ON m.merchant_id = r.merchant_id 
WHERE r.business_date >= '2026-11-01' 
AND r.business_date <= '2026-11-07' 
GROUP BY r.merchant_id, m.merchant_name, m.category 
ORDER BY net_vnd DESC,
 r.merchant_id ASC LIMIT 5;



