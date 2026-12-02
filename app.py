import streamlit as st
import requests
import base64
import json

# ==========================================
# 1. CẤU HÌNH TRANG & API KEY
# ==========================================
st.set_page_config(
    page_title="BookLens - Tra cứu Sách bằng Hình ảnh",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)


GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
TAVILY_API_KEY = st.secrets["TAVILY_API_KEY"]

# Tinh chỉnh nhẹ CSS cho giao diện mềm mại, dễ đọc hơn
st.markdown("""
    <style>
    .stButton>button {
        border-radius: 8px;
        font-weight: 600;
        height: 3em;
    }
    .book-card {
        padding: 15px;
        border-radius: 10px;
        background-color: #f8f9fa;
        margin-bottom: 10px;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 2. THANH BÊN (SIDEBAR) - HƯỚNG DẪN & THÔNG TIN
# ==========================================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2232/2232688.png", width=80)
    st.title("BookLens AI")
    st.caption("Hệ thống nhận diện bìa sách & tra cứu thông tin văn học tự động.")
    
    st.divider()
    st.subheader("📌 Quy trình 3 bước:")
    st.markdown("""
    1. **Tải ảnh lên:** Chọn ảnh chụp bìa sách hoặc trang trích dẫn.
    2. **Chọn nhu cầu:** Chọn loại thông tin muốn tìm (Tóm tắt, Review, Tác giả...).
    3. **Khám phá:** Hệ thống tự đọc chữ, lọc nhiễu và trả về kết quả chính xác.
    """)
    
    st.divider()
    st.info("💡 **Mẹo:** Chụp ảnh thẳng góc, đủ sáng giúp hệ thống nhận diện tên sách và tác giả chuẩn xác nhất.")

# ==========================================
# 3. CÁC HÀM XỬ LÝ LÕI
# ==========================================
def xu_ly_anh_va_loc_tu_khoa(file_anh):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    anh_base64 = base64.b64encode(file_anh.getvalue()).decode("utf-8")
    
    cau_lenh = """
    Bạn là chuyên gia phân tích dữ liệu Sách và Văn học. Hãy thực hiện 2 nhiệm vụ sau với bức ảnh này:
    1. OCR: Đọc và chép lại toàn bộ văn bản xuất hiện trên ảnh.
    2. Lọc từ khóa chuyên biệt cho Sách & Văn học: Rút trích ra TÊN SÁCH và TÊN TÁC GIẢ (nếu có trên ảnh), tạo thành 1 cụm từ khóa tìm kiếm chuẩn xác nhất về cuốn sách này (ví dụ: 'Sách Đàn ông sao Hỏa đàn bà sao Kim John Gray'). 
    Loại bỏ hoàn toàn từ gây nhiễu (nhà xuất bản, giá tiền, số tái bản, mã vạch, khẩu hiệu quảng cáo).

    Trả về định dạng JSON chính xác (không kèm markdown):
    {"van_ban_tho": "toàn bộ chữ đọc được", "tu_khoa_chinh": "từ khóa chính đã gắn ngữ cảnh sách"}
    """
    
    payload = {
        "contents": [{
            "parts": [
                {"text": cau_lenh},
                {"inline_data": {"mime_type": file_anh.type, "data": anh_base64}}
            ]
        }],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    
    response = requests.post(url, json=payload)
    du_lieu = response.json()
    
    if "error" in du_lieu:
        return {"van_ban_tho": f"Lỗi API: {du_lieu['error'].get('message')}", "tu_khoa_chinh": ""}
        
    try:
        noi_dung_tra_ve = du_lieu["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(noi_dung_tra_ve)
    except Exception as e:
        return {"van_ban_tho": f"Lỗi xử lý dữ liệu: {str(e)}", "tu_khoa_chinh": ""}

from urllib.parse import urlparse

# 1. Sửa lại hàm tìm kiếm để lấy tóm tắt ngắn gọn
def tim_kiem_thong_tin_sach(tu_khoa, muc_dich):
    url = "https://api.tavily.com/search"
    tu_khoa_sach = tu_khoa if any(w in tu_khoa.lower() for w in ["sách", "văn học", "tiểu thuyết"]) else f"sách {tu_khoa}"
    cau_truy_van = f"{tu_khoa_sach} - {muc_dich}"
    
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": cau_truy_van,
        "search_depth": "basic", # Dùng basic để đoạn tóm tắt ngắn gọn, không bị dài dòng
        "max_results": 5,
        "exclude_domains": ["tiktok.com", "facebook.com", "youtube.com", "instagram.com"]
    }
    response = requests.post(url, json=payload)
    return response.json().get("results", [])

# 2. Thay thế đoạn hiển thị bên trong "with tab1:" bằng đoạn code này:
            with tab1:
                if tu_khoa:
                    st.success(f"**Tác phẩm được nhận diện:** {tu_khoa}")
                    if danh_sach_ket_qua:
                        for item in danh_sach_ket_qua:
                            # Lấy tên miền ngắn gọn (ví dụ: wikipedia.org) thay vì hiện cả link dài
                            ten_mien = urlparse(item['url']).netloc.replace("www.", "")
                            
                            # Cắt ngắn mô tả xuống 180 ký tự cho gọn mắt
                            noi_dung_day_du = item.get('content', '').strip()
                            tom_tat_ngan = noi_dung_day_du[:180] + "..." if len(noi_dung_day_du) > 180 else noi_dung_day_du
                            
                            with st.container(border=True):
                                st.markdown(f"**[{item['title']}]({item['url']})** · `{ten_mien}`")
                                st.write(tom_tat_ngan)
                                
                                # Nếu nội dung dài hơn 180 ký tự thì ẩn bớt vào nút bấm mở rộng
                                if len(noi_dung_day_du) > 180:
                                    with st.expander("Xem thêm trích đoạn"):
                                        st.write(noi_dung_day_du)
                    else:
                        st.warning("Chưa tìm thấy bài viết phù hợp. Bạn có thể sang tab bên cạnh để chỉnh sửa lại từ khóa.")
                else:
                    st.error("Không nhận diện được tên sách từ ảnh này. Vui lòng thử ảnh rõ nét hơn.")

# ==========================================
# 4. GIAO DIỆN CHÍNH (MAIN UI)
# ==========================================
st.title("📚 Trợ lý Tra cứu Sách & Văn học Thông minh")
st.write("Biến hình ảnh bìa sách thành kho tàng thông tin chỉ với một cú chạm.")

# Khu vực tải ảnh đóng khung gọn gàng
with st.container(border=True):
    uploaded_file = st.file_uploader(
        "📤 Kéo thả hoặc chọn ảnh bìa sách từ máy tính / điện thoại (JPG, JPEG, PNG)",
        type=["jpg", "jpeg", "png"]
    )

if uploaded_file is not None:
    st.write("") # Tạo khoảng trống thoáng mắt
    col_anh, col_noi_dung = st.columns([1, 2.2], gap="large")
    
    # Cột trái: Hiển thị ảnh trong khung
    with col_anh:
        with st.container(border=True):
            st.image(uploaded_file, caption="Ảnh bìa sách của bạn", use_container_width=True)
            
    # Cột phải: Điều khiển và hiển thị kết quả theo Tab
    with col_noi_dung:
        with st.container(border=True):
            muc_dich_tim_kiem = st.selectbox(
                "🎯 Bạn muốn tìm hiểu điều gì về cuốn sách này?",
                [
                    "Tổng quan & Tóm tắt nội dung sách",
                    "Review & Đánh giá từ độc giả",
                    "Thông tin Tác giả & Hoàn cảnh sáng tác",
                    "Nhà xuất bản, Giá bán & Nơi mua sách"
                ]
            )
            
            nut_tim_kiem = st.button("🔍 Quét chữ & Tìm kiếm ngay", type="primary", use_container_width=True)

        if nut_tim_kiem:
            with st.status("Đang phân tích hình ảnh và tra cứu dữ liệu...", expanded=True) as status:
                st.write("👁️ Đang đọc chữ trên bìa sách (OCR)...")
                ket_qua_ai = xu_ly_anh_va_loc_tu_khoa(uploaded_file)
                van_ban_tho = ket_qua_ai.get("van_ban_tho", "")
                tu_khoa = ket_qua_ai.get("tu_khoa_chinh", "")
                
                danh_sach_ket_qua = []
                if tu_khoa:
                    st.write(f"🎯 Đã nhận diện tác phẩm: **{tu_khoa}**")
                    st.write("🌐 Đang tìm kiếm tài liệu văn học liên quan...")
                    danh_sach_ket_qua = tim_kiem_thong_tin_sach(tu_khoa, muc_dich_tim_kiem)
                
                status.update(label="Hoàn tất tra cứu!", state="complete", expanded=False)

            # Chia 2 Tab rõ ràng để giao diện không bị rối
            tab1, tab2 = st.tabs(["📖 Kết quả Tra cứu Sách", "⚙️ Chi tiết OCR & Bộ lọc Từ khóa"])
            
            with tab1:
                if tu_khoa:
                    st.success(f"**Tác phẩm được nhận diện:** {tu_khoa}")
                    if danh_sach_ket_qua:
                        for item in danh_sach_ket_qua:
                            with st.container(border=True):
                                st.markdown(f"#### [{item['title']}]({item['url']})")
                                st.caption(f"Nguồn: {item['url']}")
                                st.write(item['content'])
                    else:
                        st.warning("Chưa tìm thấy bài viết phù hợp. Bạn có thể sang tab bên cạnh để chỉnh sửa lại từ khóa.")
                else:
                    st.error("Không nhận diện được tên sách từ ảnh này. Vui lòng thử ảnh rõ nét hơn.")

            with tab2:
                st.markdown("**1. Toàn bộ văn bản thô quét được (Bao gồm cả từ gây nhiễu):**")
                st.text_area("Văn bản OCR:", value=van_ban_tho, height=120, label_visibility="collapsed")
                
                st.markdown("**2. Từ khóa chính sau khi AI loại bỏ nhiễu:**")
                st.code(tu_khoa, language="text")
                st.caption("Hệ thống đã tự động lược bỏ tên nhà xuất bản, giá bìa và các thông tin phụ để tối ưu kết quả tìm kiếm.")
else:
    # Màn hình chào mừng thân thiện khi chưa tải ảnh lên
    st.info("👆 Hãy tải lên một bức ảnh bìa sách ở khung phía trên để bắt đầu trải nghiệm!")
