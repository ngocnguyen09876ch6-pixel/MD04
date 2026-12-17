# Checklist review code pipeline (dùng cho người và cho prompt code.review)

1. **Đúng dữ liệu**: tiền dùng số nguyên/Decimal; múi giờ & ranh giới ngày; lọc trạng thái; grain sau join.
2. **Không mất dữ liệu âm thầm**: không `except: pass`; dòng lỗi vào quarantine kèm lý do; đếm vào = sạch + lỗi + trùng.
3. **Idempotent**: chạy lại cùng input cho cùng output (overwrite/merge theo khoá, ghi atomic).
4. **Bảo mật**: không ghép chuỗi SQL; không hard-code credential; không log PII.
5. **Vận hành**: log có cấu trúc, metrics, exit code khác 0 khi lỗi; cấu hình qua tham số/biến môi trường.
6. **Hiệu năng**: tránh vòng lặp từng dòng khi có thao tác vector/SQL; đóng kết nối/file (context manager).
7. **Kiểm thử**: hàm thuần, có test case biên, test chạy lại (idempotency), test bất biến.
