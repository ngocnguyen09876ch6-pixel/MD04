-- Business question: Danh sách giao dịch cần tra soát (mọi kết quả khác MATCHED),
-- ưu tiên chênh lệch tiền lớn nhất. Dùng LEFT JOIN vì ORPHAN_IN_BANK không có merchant.
-- TODO (Buổi 1): viết SQL bằng prompt sql.generate (P1.2), rồi review (P1.3).
SELECT r.txn_id AS txn_id, r.result AS result, r.merchant_id AS merchant_id, m.merchant_name AS merchant_name, m.category AS category, r.business_date AS business_date, r.settle_date AS settle_date, r.bank_ref AS bank_ref, r.gateway_amount_vnd AS gateway_amount_vnd, r.bank_amount_vnd AS bank_amount_vnd, 
COALESCE(r.gateway_amount_vnd, 0) - COALESCE(r.bank_amount_vnd, 0) AS diff_vnd,
 ABS(COALESCE(r.gateway_amount_vnd, 0) - COALESCE(r.bank_amount_vnd, 0)) AS abs_diff_vnd
  FROM mart_reconciliation AS r 
  LEFT JOIN dim_merchants AS m
 ON m.merchant_id = r.merchant_id 
 WHERE r.result IS NULL OR r.result <> 'MATCHED' 
 ORDER BY abs_diff_vnd DESC, r.business_date ASC, r.txn_id ASC, r.bank_ref ASC
