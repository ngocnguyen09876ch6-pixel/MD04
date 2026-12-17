-- Business question: Tăng trưởng GMV tuần sau so với tuần trước theo ngành hàng.
-- Tuần 1 = 01-07/11, tuần 2 = 08-14/11. Kỹ thuật: LAG().
-- TODO (Buổi 1): viết SQL bằng prompt sql.generate (P1.2), rồi review (P1.3).
WITH weekly AS (
    SELECT 
        r.category AS category, 
        CASE 
            WHEN r.business_date <= '2026-11-07' THEN 1 
            ELSE 2 
        END AS week_no, 
        SUM(r.gross_vnd) AS gmv_vnd 
    FROM mart_daily_merchant_revenue AS r 
    WHERE r.business_date BETWEEN '2026-11-01' AND '2026-11-14' 
    GROUP BY r.category, week_no
), 
lagged AS (
    SELECT 
        category, 
        week_no, 
        gmv_vnd, 
        LAG(gmv_vnd) OVER (PARTITION BY category ORDER BY week_no) AS prev_gmv_vnd 
    FROM weekly
) 
SELECT 
    category, 
    prev_gmv_vnd AS week1_gmv_vnd, 
    gmv_vnd AS week2_gmv_vnd, 
    ROUND(100.0 * (gmv_vnd - prev_gmv_vnd) / NULLIF(prev_gmv_vnd, 0), 2) AS wow_pct 
FROM lagged 
WHERE week_no = 2 
ORDER BY wow_pct DESC, category ASC;
