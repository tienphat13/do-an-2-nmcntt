import streamlit as st
import requests
import base64
import json

# ==========================================
# 1. CHỈ CẦN ĐIỀN 2 API KEY CỦA BẠN VÀO ĐÂY
# ==========================================
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
TAVILY_API_KEY = st.secrets["TAVILY_API_KEY"]
# ==========================================
# 2. HÀM ĐỌC CHỮ (OCR) VÀ LỌC TỪ KHÓA BẰNG GEMINI
# ==========================================
def xu_ly_anh_va_loc_tu_khoa(file_anh):
    # Sử dụng model gemini-2.5-flash (hoặc đổi thành gemini-2.0-flash nếu báo lỗi model)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"    
    anh_base64 = base64.b64encode(file_anh.getvalue()).decode("utf-8")
    
    cau_lenh = """
    Hãy thực hiện 2 nhiệm vụ sau với bức ảnh này:
    1. OCR: Đọc và chép lại toàn bộ văn bản xuất hiện trên ảnh.
    2. Lọc từ khóa: Từ văn bản vừa đọc, hãy rút trích ra 1 cụm TỪ KHÓA CHÍNH XÁC NHẤT đại diện cho nội dung/sản phẩm/tên sách chính để tìm kiếm trên Google (loại bỏ từ gây nhiễu như giá tiền, nhà xuất bản, mã vạch, khẩu hiệu phụ).

    Trả về kết quả theo định dạng JSON chính xác như sau (không kèm ký tự markdown):
    {"van_ban_tho": "toàn bộ chữ đọc được", "tu_khoa_chinh": "từ khóa chính đã lọc"}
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
    
    # Nếu Google trả về lỗi, in thẳng chi tiết lỗi đó ra màn hình
    if "error" in du_lieu:
        chi_tiet_loi = du_lieu["error"].get("message", str(du_lieu))
        return {"van_ban_tho": f"CHI TIẾT LỖI TỪ GOOGLE: {chi_tiet_loi}", "tu_khoa_chinh": ""}
        
    try:
        noi_dung_tra_ve = du_lieu["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(noi_dung_tra_ve)
    except Exception as e:
        return {"van_ban_tho": f"Lỗi xử lý dữ liệu: {str(e)} | Phản hồi gốc: {str(du_lieu)}", "tu_khoa_chinh": ""}
# ==========================================
# 3. HÀM TÌM KIẾM THÔNG TIN BẰNG TAVILY
# ==========================================
def tim_kiem_thong_tin(tu_khoa):
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": tu_khoa,
        "max_results": 5
    }
    response = requests.post(url, json=payload)
    return response.json().get("results", [])

# ==========================================
# 4. GIAO DIỆN TRANG WEB (STREAMLIT)
# ==========================================
st.set_page_config(page_title="Đồ án OCR & Search", layout="wide")
st.title("Hệ thống Đọc chữ từ Ảnh & Tìm kiếm Thông minh")

uploaded_file = st.file_uploader("Tải lên một bức ảnh bất kỳ (Bìa sách, sản phẩm, poster...)", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.image(uploaded_file, caption="Ảnh đã tải lên", use_container_width=True)
        
    with col2:
        if st.button("Quét chữ & Tìm kiếm", type="primary"):
            with st.spinner("Đang đọc chữ trên ảnh và lọc từ khóa chính..."):
                ket_qua_ai = xu_ly_anh_va_loc_tu_khoa(uploaded_file)
            
            van_ban_tho = ket_qua_ai.get("van_ban_tho", "")
            tu_khoa = ket_qua_ai.get("tu_khoa_chinh", "")
            
            st.subheader("1. Toàn bộ chữ đọc được trên ảnh (OCR):")
            st.text_area("Văn bản thô:", value=van_ban_tho, height=120)
            
            if tu_khoa:
                st.subheader("2. Từ khóa chính đã loại bỏ nhiễu:")
                tu_khoa_sua = st.text_input("Từ khóa dùng để tìm kiếm:", value=tu_khoa)
                
                with st.spinner(f"Đang tìm kiếm thông tin cho '{tu_khoa_sua}'..."):
                    danh_sach_ket_qua = tim_kiem_thong_tin(tu_khoa_sua)
                
                st.subheader("3. Kết quả tìm kiếm:")
                for item in danh_sach_ket_qua:
                    st.markdown(f"### [{item['title']}]({item['url']})")
                    st.write(item['content'])
                    st.divider()