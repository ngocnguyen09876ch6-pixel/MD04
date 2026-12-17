-- Business question: Tóm tắt kết quả đối soát gateway vs ngân hàng.
-- Grain: 1 dòng / result. diff_vnd = gateway - bank (NULL coi như 0).
-- TODO (Buổi 1): viết SQL bằng prompt sql.generate (P1.2), rồi review (P1.3).
SELECT 
    r.result AS result, 
    COUNT(*) AS n_txn, 
    SUM(COALESCE(r.gateway_amount_vnd, 0)) AS total_gateway_amount_vnd,
    SUM(COALESCE(r.bank_amount_vnd, 0)) AS total_bank_amount_vnd, 
    SUM(COALESCE(r.gateway_amount_vnd, 0) - COALESCE(r.bank_amount_vnd, 0)) AS total_diff_vnd,
    SUM(ABS(COALESCE(r.gateway_amount_vnd, 0) - COALESCE(r.bank_amount_vnd, 0))) AS total_abs_diff_vnd 
FROM mart_reconciliation AS r
GROUP BY r.result 
ORDER BY n_txn DESC, r.result ASC;