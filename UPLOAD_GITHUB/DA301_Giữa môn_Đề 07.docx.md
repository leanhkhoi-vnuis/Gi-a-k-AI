# **DA301 ĐỀ THI THỰC HÀNH GIỮA MÔN** **ĐỀ 07**

**Phân tích hiệu quả bán hàng và rủi ro hạn sử dụng**

### **BỐI CẢNH**

Chuỗi thực phẩm Tươi Mỗi Ngày là doanh nghiệp giả định. Giám đốc Vận hành muốn tăng doanh thu thực phẩm tươi. Trưởng phòng Mua hàng đề nghị xem xét thêm tuổi hạn sử dụng tại ngày bán và số giao dịch trả lại. Do dữ liệu hiện chỉ bao phủ giao dịch bán, nhóm phải nêu giới hạn khi đưa ra nhận định về hàng hủy hoặc tồn kho.

Ban Giám đốc giao nhóm xây dựng Data Analytics Agent để trả lời câu hỏi: Cửa hàng và nhóm hàng nào đóng góp vào thay đổi lợi nhuận gộp giữa quý III và quý IV, và giao dịch cận hạn có đặc điểm gì?

### **Task 1 Thiết kế sản phẩm và phân chia phần việc**

Trình bày kiến trúc từ nhận dữ liệu đến báo cáo; xác định đầu vào, đầu ra, công cụ và ít nhất 3 chốt kiểm tra. Chỉ rõ khi nào Agent được tiếp tục, khi nào cần dừng để con người kiểm tra.

Xây dựng ít nhất 4 Skills cho chuẩn bị dữ liệu, EDA, KPI và chẩn đoán. Mỗi Skill có mục tiêu, input, output, cách gọi và điều kiện kiểm tra. Phân công phù hợp với số thành viên thực tế; xác định sản phẩm bàn giao và cách tích hợp thành một Agent hoạt động.

### **Task 2 Chuẩn bị và hợp nhất dữ liệu**

Dùng toàn bộ dữ liệu trong Du\_lieu/De\_07. Hai nguồn source\_A.csv và source\_B.csv có tổng 48.480 dòng giao dịch thô. Các bảng còn lại gồm units.csv, items.csv, parties.csv, targets.csv, context.csv và events.csv. Đọc DATA\_DICTIONARY.md và schema\_mapping.json trước khi xử lý.

Khảo sát kiểu dữ liệu, giá trị khuyết, mã không hợp lệ, bản xuất lặp và ngoại lai. Chuẩn hóa theo quy tắc đã cung cấp; xuất clean.csv, quarantine.csv, duplicates.csv và báo cáo chất lượng trước/sau. Mỗi dòng cách ly hoặc bản dư phải có dấu vết tệp, dòng nguồn và lý do.

Đối soát số dòng đầu vào bằng tổng số dòng sạch, cách ly và bản dư. Không tự điền mã, ngày hoặc giá bị thiếu. Ngoại lai còn hợp lệ phải được giữ lại và giải thích, không xóa chỉ vì lớn.

Nối các danh mục đúng khóa. Tổng hợp nhật ký events về một dòng cho mỗi record\_id trước khi nối. Tổng hợp KPI về tháng và đơn vị trước khi đối chiếu chỉ tiêu. Kiểm tra số giao dịch và tổng doanh thu không bị tăng do phép nối.

Sản phẩm phải xử lý toàn bộ dữ liệu bằng công cụ tính toán; không đưa hàng chục nghìn dòng vào prompt để AI tự tính hoặc chỉ làm trên một mẫu nhỏ.

### **Task 3 Khám phá dữ liệu và hình thành giả thuyết**

Trên giao dịch COMPLETED, tính số quan sát, mean, median, độ lệch chuẩn, min, max, P25 và P75 của doanh thu mỗi giao dịch. Ghi rõ quy ước độ lệch chuẩn. Tạo ít nhất 4 biểu đồ thể hiện phân phối, xu hướng tháng, so sánh nhóm và quan hệ hai biến.

Giải thích ý nghĩa từng chỉ số vừa tính trong bối cảnh dữ liệu của đề, gồm đơn vị và tập quan sát. Dùng số liệu bài làm để giải thích vì sao mean có thể khác median và độ lệch chuẩn cho biết mức phân tán như thế nào; không chỉ chép định nghĩa.

Phân tích quan hệ giữa shelf\_days\_remaining và discount\_rate; chọn Pearson hoặc Spearman và giải thích lựa chọn, nêu số cặp hợp lệ. Diễn giải chiều, mức độ liên hệ và giới hạn của hệ số. Kiểm tra ít nhất 2 ngoại lai và nêu 2 giả thuyết có thể kiểm chứng liên quan đến hạn sử dụng còn lại, giảm giá và cơ cấu mặt hàng.

### **Task 4 Tính KPI và phân tích chẩn đoán**

Tính 5 KPI chung trong từ điển dữ liệu: doanh thu, lợi nhuận gộp, biên lợi nhuận, giá trị giao dịch hoàn tất bình quân và tỷ lệ hoàn thành chỉ tiêu. Tính thêm KPI riêng ở Mục 5 của từ điển. Với từng KPI, nêu công thức, đơn vị, cấp dữ liệu, tử số/mẫu số, cách xử lý mẫu số bằng 0 và ý nghĩa giá trị tính được đối với doanh nghiệp.

So sánh quý III với quý IV năm 2025\. Phân rã biến động lợi nhuận gộp theo ít nhất 2 chiều trong sản phẩm, vùng, kênh và phân khúc. Đối soát từng chiều riêng với biến động tổng; kiểm tra 2 giả thuyết đã nêu.

So sánh giao dịch còn \<= 3 ngày sử dụng với nhóm còn \> 3 ngày; không tính tỷ lệ hủy hàng hoặc vòng quay kho vì không có dữ liệu nhập, tồn và hủy.

### **Task 5 Kiểm thử và triển khai sản phẩm**

Thực hiện ít nhất 8 test: chuẩn hóa; bản lặp; cách ly; ngoại lai hợp lệ; nối bảng; KPI; nạp lại; thiếu cột. Mỗi test có đầu vào, kết quả kỳ vọng, kết quả thực tế và kết luận. Kiểm tra độc lập ít nhất 3 KPI bằng mã hoặc công thức tách khỏi phần tính chính.

Thử lô replay\_batch.csv hai lần trên bản sao trạng thái và chứng minh không tăng trùng khóa. Ghi nhận một lỗi đã sửa, kết quả trước/sau và thời gian của 2 lần chạy cùng dữ liệu. Thiếu cột bắt buộc phải báo lỗi và giữ kết quả hợp lệ trước đó.

### **TRIỂN KHAI VÀ BÀN GIAO**

Triển khai AI Agent lên Vercel hoặc nền tảng trực tuyến có chức năng tương đương. Qua URL đã nộp, giảng viên phải tiếp nhận/chọn được dữ liệu, kích hoạt Agent xử lý và xem/tải kết quả. Nếu tách giao diện và dịch vụ xử lý, cả hai phải hoạt động trực tuyến; trang chỉ hiển thị kết quả làm sẵn chưa đáp ứng yêu cầu.

### **SẢN PHẨM NỘP**

1\. URL Agent đã triển khai, hướng dẫn truy cập và tài khoản thử nếu có đăng nhập. Nộp kèm mã/cấu hình Agent, ít nhất 4 Skills, hướng dẫn chạy/triển khai, thư viện và nhật ký chạy. Giữ nguyên dữ liệu gốc; kết quả nằm riêng.

2\. Hồ sơ dữ liệu và phân tích: bảng sạch, cách ly, bản dư; báo cáo chất lượng; EDA, bảng KPI, bảng đóng góp, biểu đồ và hồ sơ kiểm thử có bằng chứng.

3\. Báo cáo 3 insight có dẫn số liệu, giải thích các chỉ số và 2 hành động nhằm điều chỉnh giảm giá hoặc kiểm tra chất lượng nhóm hàng. Mỗi hành động nêu đối tượng, cách thực hiện, KPI theo dõi và giới hạn. Kèm slide và bảng phần việc của các thành viên.

Nhóm tự chọn công cụ xây dựng Agent, không bắt buộc Antigravity. Được dùng mã, thư viện và AI hỗ trợ; phải kiểm chứng và lưu dấu vết. Demo qua URL đã triển khai; mỗi thành viên giải thích phần việc, chỉ số và phép kiểm tra của mình. Dữ liệu trong bộ đề là giả lập.

Nhóm sinh viên nộp sản phẩm hoàn thành vào link sau:

[Biểu mẫu nộp sản phẩm DA301](https://rikkeieducation.sg.larksuite.com/share/base/form/shrlgopNQSltKN5947WisOnXkGc)

**Hạn cuối: 12h00 trưa ngày 07/12/2026.**