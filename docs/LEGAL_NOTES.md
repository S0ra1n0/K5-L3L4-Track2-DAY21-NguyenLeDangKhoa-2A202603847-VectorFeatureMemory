# Ghi chú pháp lý Day 21

← [README](../README.md) · Memo Phần E: [LAB](LAB.md)

> [!WARNING]
> Đây là tóm tắt của người soạn lab để làm đầu vào cho memo, **không phải tư vấn pháp lý**. Memo phải dẫn theo bản chính thức. Lab không quyết định thay bạn hệ thống thuộc cấp độ nào, vector thuộc loại thông tin nào, hay trường hợp nào được giữ lại hồ sơ.

## 2.5 Pháp lý và vận hành (đầu vào cho memo Phần E)

- **Nghị định 13/2023/NĐ-CP đã hết hiệu lực.** Từ 01/01/2026 áp dụng **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** (Điều 38) và **Nghị định 356/2025/NĐ-CP** (Điều 42 nghị định ghi NĐ 13 hết hiệu lực). Memo không được dẫn NĐ 13 như văn bản còn hiệu lực. Người soạn đã đọc nguyên văn hai văn bản này (bản ký số đăng trên Cổng TTĐT Chính phủ). Các điểm liên quan tới lab:
  - **Dữ liệu nhạy cảm.** NĐ 356, Điều 4 khoản 1 điểm k, xếp vào dữ liệu nhạy cảm: thông tin thẻ ngân hàng, lịch sử giao dịch tài khoản, thông tin tài chính và lịch sử giao dịch của khách hàng tại tổ chức tín dụng và trung gian thanh toán. Điều 4 khoản 2 yêu cầu quy định phân quyền hạn chế truy cập, quy trình xử lý và biện pháp bảo mật cho loại dữ liệu này. Bộ nhớ tra cứu của lab giữ đúng loại dữ liệu đó.
  - **Quyền xoá có điều kiện.** Luật 91, Điều 4 khoản 1 điểm d, cho chủ thể quyền yêu cầu xoá. Điều 14 khoản 1 liệt kê các trường hợp xoá, trong đó có khi chủ thể yêu cầu, khi hết thời hạn lưu trữ theo luật, và khi đã xong mục đích xử lý. Điều 14 khoản 2 loại trừ các trường hợp ở Điều 19, tức xử lý không cần đồng ý, trong đó có phòng, chống tội phạm và vi phạm pháp luật (Điều 19 khoản 1 điểm b) và "trường hợp khác theo quy định của pháp luật". Điều 14 khoản 5: không xoá được vì lý do chính đáng thì phải thông báo cho chủ thể. Điều 14 khoản 3: xoá phải bằng biện pháp an toàn, chặn khôi phục trái phép.
  - **Thời hạn xử lý yêu cầu xoá.** NĐ 356, Điều 5 khoản 4: phản hồi trong 02 ngày làm việc và thực hiện trong 20 ngày; 30 ngày nếu cần bên xử lý hoặc bên thứ ba thực hiện; gia hạn tối đa một lần, không quá 20 ngày, có nêu lý do.
  - **Ngân hàng.** Luật 91, Điều 27 khoản 1: thực hiện đầy đủ quy định về dữ liệu nhạy cảm và chuẩn an toàn của ngành; thông báo cho chủ thể khi lộ, mất thông tin tài khoản. NĐ 356, Điều 8: ghi log mọi hoạt động xử lý dữ liệu cá nhân, đánh giá tuân thủ hằng năm, thông báo lộ dữ liệu nhạy cảm trong 72 giờ cho cơ quan chuyên trách và chủ thể. Luật 91, Điều 23 khoản 1, cũng đặt mốc chậm nhất 72 giờ để báo cơ quan chuyên trách khi vi phạm có thể xâm phạm tính mạng, sức khoẻ, danh dự, nhân phẩm hay tài sản của chủ thể.
  - **AI và dữ liệu lớn.** Luật 91, Điều 30: xử lý dữ liệu cá nhân bằng AI phải phân loại theo mức rủi ro; hệ thống phải có xác thực, định danh và phân quyền truy cập. NĐ 356, Điều 9 bổ sung chính sách lưu và xoá, xác thực đa yếu tố và giám sát liên tục.
  - **Khử nhận dạng.** Luật 91, Điều 2 khoản 1: dữ liệu sau khi khử nhận dạng không còn là dữ liệu cá nhân. Điều 12 khoản 1: dữ liệu đã mã hoá vẫn là dữ liệu cá nhân. Một embedding tính từ giao dịch của một khách hàng có còn "xác định hoặc giúp xác định" khách hàng đó không là câu hỏi memo phải trả lời, không mặc định.
  - **Điều lab không kết luận.** Ngân hàng phải giữ hồ sơ giao dịch bao lâu do các luật chuyên ngành khác quy định, lab không đọc các luật đó. Lab chỉ mô phỏng phần kỹ thuật: sau khi lệnh xoá hoàn tất, không truy vấn nào còn trả về bản ghi đó. Việc bạn thiết kế xoá hay giữ lại, khử nhận dạng hay cách ly, phải viện dẫn được điều khoản.
- **Thông tư 09/2020/TT-NHNN** quy định về an toàn hệ thống thông tin trong hoạt động ngân hàng, ký ngày 21/10/2020. Theo Điều 56, thông tư có hiệu lực từ 01/01/2021 và thay Thông tư 18/2018. Người soạn đã đọc nguyên văn, nhưng **chưa kiểm tra các thông tư sửa đổi sau năm 2020**. Trước khi dẫn, bạn phải tự xác minh hiệu lực hiện hành. Các điểm liên quan tới lab:
  - **Phân loại thông tin (Điều 4).** "Thông tin cá nhân" gồm thông tin định danh khách hàng và thông tin về tài khoản, tiền gửi, tài sản gửi, **giao dịch** (khoản 3). "Thông tin bí mật" gồm bí mật nhà nước và thông tin hạn chế tiếp cận theo quy định của tổ chức (khoản 4). Điều 8 khoản 3 bắt buộc mã hoá, hoặc có biện pháp bảo vệ, khi tạo lập, trao đổi và lưu trữ thông tin bí mật. Điều 8 khoản 4 yêu cầu hệ thống từ cấp độ 3 có phương án chống thất thoát dữ liệu. Ngân hàng xếp vector giao dịch vào loại nào thì nghĩa vụ mã hoá khi lưu đi theo loại đó. Memo phải nói rõ bạn chọn loại nào và vì sao.
  - **Cấp độ hệ thống (Điều 5).** Cấp độ 3 gồm hệ thống phục vụ khách hàng phải chạy 24/7 và không chấp nhận ngừng ngoài kế hoạch (khoản 4 điểm c). Cấp độ 4 gồm hệ thống phục vụ khách hàng có dữ liệu từ 10 triệu khách trở lên (khoản 5 điểm b). Hệ thống gồm nhiều thành phần lấy cấp độ cao nhất của các thành phần (khoản 7). Bước tra cứu nằm trong luồng phê duyệt thẻ thuộc cấp nào thì bạn tự lập luận.
  - **Vận hành (Điều 20).** Từ cấp độ 3 phải có quy trình vận hành: bật tắt, sao lưu và khôi phục, xử lý sự cố, giám sát và ghi log; rà soát hằng năm (khoản 1). Môi trường production của hệ thống từ cấp độ 3, hoặc hệ thống xử lý dữ liệu cá nhân của khách hàng, phải tách khỏi môi trường phát triển và kiểm thử (khoản 3). Với hệ thống xử lý giao dịch khách hàng (khoản 4):
    - một người không được vừa khởi tạo vừa phê duyệt;
    - có biện pháp bảo đảm toàn vẹn;
    - mọi thao tác đều được ghi log.
  - **Sao lưu (Điều 22).** Từ cấp độ 3:
    - sao lưu tự động trong 24 giờ;
    - bản sao lưu đưa ra nơi khác chậm nhất ngày làm việc kế tiếp;
    - thử khôi phục ít nhất mỗi năm một lần.
  - **Log (Điều 26).** Từ cấp độ 2 phải ghi đăng nhập, thay đổi cấu hình, truy cập dữ liệu quan trọng và lỗi; từ cấp độ 3 ghi thêm hiệu năng. Thời gian lưu log:
    - cấp độ 2: 1 tháng trực tuyến, 6 tháng sao lưu;
    - từ cấp độ 3: 3 tháng trực tuyến, tập trung, và 1 năm sao lưu.

    Quản trị viên không được xoá hay sửa log hoạt động của chính mình (khoản 4). Các máy phải đồng bộ thời gian (khoản 5).
  - **Tài khoản và quyền (Điều 28, 30).** Mỗi người một tài khoản; tài khoản dùng chung phải được phê duyệt và gắn trách nhiệm cá nhân (Điều 28 khoản 1 điểm b). Tài khoản dịch vụ phải gán cho một người chịu trách nhiệm và chỉ dùng đúng mục đích (điểm c). Từ cấp độ 3, hoặc hệ thống có dữ liệu cá nhân khách hàng, tài khoản quản trị phải được kiểm soát, giám sát, giới hạn thời gian và truy cập qua máy trung gian (điểm d). Phân quyền tối thiểu, tới mức chức năng và quyền đọc, ghi, xoá, thực thi (Điều 30 khoản 3). Đối chiếu với các tài khoản `BYPASSRLS` và `SECURITY DEFINER` ở Phần C4 ([LAB](LAB.md)).
  - **Đưa vào production và thay đổi (Điều 37, 41, 42).** Hệ thống mới hoặc nâng cấp từ cấp độ 2 phải có tài liệu thiết kế an toàn làm cùng yêu cầu nghiệp vụ, có kế hoạch kiểm thử, và báo cáo kiểm thử được duyệt trước khi lên production (Điều 37). Mỗi thay đổi phải được ghi nhận, lập kế hoạch, kiểm thử và phê duyệt, và **phải có phương án khôi phục nếu thay đổi thất bại** (Điều 41). Từ cấp độ 3, đổi phiên bản hệ quản trị cơ sở dữ liệu hay middleware phải kiểm thử ảnh hưởng. Từ cấp độ 3, hoặc hệ thống có dữ liệu cá nhân khách hàng, phải kiểm tra an toàn trước khi lên production và kiểm tra định kỳ (Điều 42).
  - **Dự phòng thảm hoạ (Điều 49–52).** Hệ thống dự phòng của hệ thống từ cấp độ 3 phải thay được hệ thống chính trong 4 giờ.
- **Câu hỏi kiến trúc cho memo.** pgvector nằm trong Postgres sẵn có, nên dùng lại được backup, audit và RLS. Qdrant là một hệ thống thứ hai, cũng phải đạt cấp độ an toàn và có cơ chế phân quyền riêng.

## Nguồn

- NĐ 13/2023 hết hiệu lực từ 01/01/2026: https://thuvienphapluat.vn/chinh-sach-phap-luat-moi/vn/ho-tro-phap-luat/chinh-sach-moi/102230/nghi-dinh-13-2023-nd-cp-ve-bao-ve-du-lieu-ca-nhan-het-hieu-luc-tu-01-01-2026
- Luật BVDLCN 91/2025/QH15 (thông qua 26/6/2025, hiệu lực 01/01/2026), NĐ 356/2025/NĐ-CP (hiệu lực 01/01/2026): Hệ thống văn bản Chính phủ, https://chinhphu.vn/?pageid=27160&docid=214590&classid=1&typegroupid=3 (người soạn đọc bản PDF ký số và bản DOCX của nghị định tải từ cổng này)
- Thông tư 09/2020/TT-NHNN: người soạn đọc nguyên văn bản .doc; chưa kiểm tra văn bản sửa đổi. Trang tra cứu: https://thuvienphapluat.vn/van-ban/Tien-te-Ngan-hang/Thong-tu-09-2020-TT-NHNN-an-toan-he-thong-thong-tin-trong-hoat-dong-ngan-hang-455885.aspx

## Phạm vi đã đọc

Pháp lý: đã đọc nguyên văn Luật 91/2025/QH15 (toàn văn) và Nghị định 356/2025/NĐ-CP (các Điều 4, 5, 8, 9, 42). Thông tư 09/2020/TT-NHNN đã đọc nguyên văn các Điều 4, 5, 8, 20–22, 26, 28, 30, 37–42, 49–52 và 56, nhưng chưa kiểm tra văn bản sửa đổi hay thay thế. Trang này là tóm tắt của người soạn, không phải tư vấn pháp lý; memo dẫn theo bản chính thức.
