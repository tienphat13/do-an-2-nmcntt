import streamlit as st
import requests
import base64
import json

# ==========================================
# 1. CẤU HÌNH API KEY
# ==========================================

GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
TAVILY_API_KEY = st.secrets["TAVILY_API_KEY"]
# ==========================================
# 2. HÀM ĐỌC CHỮ (OCR) VÀ LỌC TỪ KHÓA CHUYÊN BIỆT CHO SÁCH
# ==========================================
def xu_ly_anh_va_loc_tu_khoa(file_anh):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    
    anh_base64 = base64.b64encode(file_anh.getvalue()).decode("utf-8")
    
    cau_lenh = """
    Bạn là chuyên gia phân tích dữ liệu Sách và Văn học. Hãy thực hiện 2 nhiệm vụ sau với bức ảnh này:
    1. OCR: Đọc và chép lại toàn bộ văn bản xuất hiện trên ảnh.
    2. Lọc từ khóa chuyên biệt cho Sách & Văn học: Từ văn bản vừa đọc, hãy rút trích ra TÊN SÁCH (hoặc tên tác phẩm văn học) và TÊN TÁC GIẢ (nếu có trên ảnh), sau đó tạo thành 1 cụm từ khóa tìm kiếm chuẩn xác nhất về cuốn sách này (ví dụ: 'Sách Đàn ông sao Hỏa đàn bà sao Kim John Gray' hoặc 'Tiểu thuyết Nhà giả kim Paulo Coelho'). 
    Yêu cầu: Loại bỏ hoàn toàn các từ gây nhiễu như tên nhà xuất bản (NXB Trẻ, Nhã Nam, Kim Đồng...), giá tiền, số tái bản, mã vạch, khẩu hiệu quảng cáo ('Best seller', 'Tặng kèm bookmark'...).

    Trả về kết quả theo định dạng JSON chính xác như sau (không kèm ký tự markdown):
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
        chi_tiet_loi = du_lieu["error"].get("message", str(du_lieu))
        return {"van_ban_tho": f"CHI TIẾT LỖI TỪ GOOGLE: {chi_tiet_loi}", "tu_khoa_chinh": ""}
        
    try:
        noi_dung_tra_ve = du_lieu["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(noi_dung_tra_ve)
    except Exception as e:
        return {"van_ban_tho": f"Lỗi xử lý dữ liệu: {str(e)}", "tu_khoa_chinh": ""}

# ==========================================
# 3. HÀM TÌM KIẾM THÔNG TIN SÁCH & VĂN HỌC
# ==========================================
def tim_kiem_thong_tin_sach(tu_khoa, muc_dich):
    url = "https://api.tavily.com/search"
    
    # Đảm bảo từ khóa luôn có ngữ cảnh sách/văn học
    tu_khoa_sach = tu_khoa
    if "sách" not in tu_khoa.lower() and "văn học" not in tu_khoa.lower() and "tiểu thuyết" not in tu_khoa.lower():
        tu_khoa_sach = f"sách {tu_khoa}"
        
    # Kết hợp từ khóa sách với mục đích tìm kiếm người dùng đã chọn
    cau_truy_van = f"{tu_khoa_sach} - {muc_dich}"
    
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": cau_truy_van,
        "search_depth": "advanced",
        "max_results": 5,
        # Loại bỏ các trang mạng xã hội dễ gây nhiễu kết quả không liên quan tới sách
        "exclude_domains": ["tiktok.com", "facebook.com", "youtube.com", "instagram.com"]
    }
    response = requests.post(url, json=payload)
    return response.json().get("results", [])

# ==========================================
# 4. GIAO DIỆN TRANG WEB (STREAMLIT)
# ==========================================
st.set_page_config(page_title="Tra cứu Sách & Văn học bằng OCR", page_icon="📚", layout="wide")

st.title("📚 Hệ thống Nhận diện Bìa sách & Tra cứu Văn học")
st.markdown("Tải lên hình ảnh bìa sách hoặc trang trích dẫn tác phẩm để hệ thống tự động trích xuất văn bản, lọc từ khóa và tìm kiếm thông tin chuyên sâu.")

uploaded_file = st.file_uploader("Bước 1: Chọn ảnh bìa sách hoặc tài liệu văn học (JPG, JPEG, PNG)", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.image(uploaded_file, caption="Hình ảnh đã tải lên", use_container_width=True)
        
    with col2:
        # Hộp chọn định hướng tìm kiếm chuyên ngành sách
        muc_dich_tim_kiem = st.selectbox(
            "Bước 2: Chọn khía cạnh thông tin muốn tra cứu về tác phẩm:",
            [
                "Tổng quan & Tóm tắt nội dung sách",
                "Review & Đánh giá từ độc giả",
                "Thông tin Tác giả & Hoàn cảnh sáng tác",
                "Nhà xuất bản, Giá bán & Nơi mua sách"
            ]
        )
        
        if st.button("Quét chữ & Tìm kiếm thông tin sách", type="primary"):
            # Giai đoạn 1 & 2: OCR và Lọc từ khóa
            with st.spinner("Đang đọc văn bản trên ảnh và lọc tên tác phẩm..."):
                ket_qua_ai = xu_ly_anh_va_loc_tu_khoa(uploaded_file)
            
            van_ban_tho = ket_qua_ai.get("van_ban_tho", "")
            tu_khoa = ket_qua_ai.get("tu_khoa_chinh", "")
            
            st.subheader("1. Toàn bộ văn bản quét được từ ảnh (OCR):")
            st.text_area("Văn bản thô:", value=van_ban_tho, height=110)
            
            if tu_khoa:
                st.subheader("2. Từ khóa tác phẩm đã loại bỏ nhiễu:")
                # Cho phép người dùng tinh chỉnh từ khóa nếu muốn (Human-in-the-loop)
                tu_khoa_sua = st.text_input("Từ khóa dùng để tìm kiếm:", value=tu_khoa)
                
                # Giai đoạn 3: Search chuyên sâu về sách
                with st.spinner(f"Đang tìm kiếm '{muc_dich_tim_kiem}' cho tác phẩm..."):
                    danh_sach_ket_qua = tim_kiem_thong_tin_sach(tu_khoa_sua, muc_dich_tim_kiem)
                
                st.subheader(f"3. Kết quả tra cứu ({muc_dich_tim_kiem}):")
                if danh_sach_ket_qua:
                    for item in danh_sach_ket_qua:
                        st.markdown(f"#### 📖 [{item['title']}]({item['url']})")
                        st.write(item['content'])
                        st.divider()
                else:
                    st.warning("Không tìm thấy kết quả phù hợp. Bạn hãy thử chỉnh sửa lại từ khóa ở ô trên và nhấn Enter.")
