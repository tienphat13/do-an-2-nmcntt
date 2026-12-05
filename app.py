import streamlit as st
import requests
import re
import yake
from urllib.parse import urlparse

# ==========================================
# 1. CẤU HÌNH TRANG & API KEY (KHÔNG DÙNG AI)
# ==========================================
st.set_page_config(
    page_title="BookLens - Tra cứu Sách bằng OCR & Thuật toán",
    layout="wide",
    initial_sidebar_state="expanded"
)

try:
    OCR_API_KEY = st.secrets["OCR_API_KEY"]
    TAVILY_API_KEY = st.secrets["TAVILY_API_KEY"]
# CSS đồng nhất cỡ chữ và giao diện thẻ
st.markdown("""
    <style>
    .stButton>button {
        border-radius: 8px;
        font-weight: 600;
        height: 3em;
    }
    .result-title {
        font-size: 17px !important;
        font-weight: 600;
        margin-bottom: 4px;
        line-height: 1.4;
    }
    .result-domain {
        font-size: 13px !important;
        color: #6B7280;
        margin-bottom: 8px;
    }
    .result-snippet {
        font-size: 15px !important;
        font-weight: 400 !important;
        line-height: 1.6;
        margin-bottom: 0px;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 2. THANH BÊN (SIDEBAR) - HƯỚNG DẪN
# ==========================================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2232/2232688.png", width=80)
    st.title("BookLens Classic")
    st.caption("Hệ thống nhận diện bìa sách bằng OCR & thuật toán thống kê từ khóa (Non-AI).")
    
    st.divider()
    st.subheader("📌 Quy trình 3 bước:")
    st.markdown("""
    1. **OCR.space:** Quét và trích xuất văn bản thô từ ảnh.
    2. **Regex + YAKE:** Loại bỏ từ nhiễu (NXB, giá bìa...) và chấm điểm từ khóa chính.
    3. **Search API:** Tra cứu thông tin sách & văn học từ từ khóa đã lọc.
    """)
    
    st.divider()
    st.info("💡 **Mẹo:** Ảnh chụp thẳng góc, đủ sáng và dung lượng dưới 1MB sẽ cho kết quả OCR chính xác nhất.")

# ==========================================
# 3. CÁC HÀM XỬ LÝ LÕI (100% NON-AI)
# ==========================================
def lam_sach_van_ban(van_ban):
    """Xóa ký tự Markdown thừa để đồng nhất cỡ chữ hiển thị"""
    if not van_ban:
        return ""
    sach = re.sub(r'[#*`_~>]', '', van_ban)
    return re.sub(r'\s+', ' ', sach).strip()

# Công cụ 1: OCR.space đọc chữ từ ảnh
def doc_chu_ocr_space(file_anh):
    url = "https://api.ocr.space/parse/image"
    payload = {
        "apikey": OCR_API_KEY,
        "language": "vnm", # Hỗ trợ tiếng Việt
        "isOverlayRequired": False,
        "OCREngine": 2     # Engine 2 nhận diện chữ in trên bìa sách/poster tốt hơn
    }
    files = {"file": (file_anh.name, file_anh.getvalue(), file_anh.type)}
    try:
        response = requests.post(url, data=payload, files=files, timeout=30)
        ket_qua = response.json()
        if ket_qua.get("IsErroredOnProcessing"):
            loi = ket_qua.get("ErrorMessage", ["Lỗi xử lý ảnh"])
            return f"LỖI OCR: {loi}"
        if ket_qua.get("ParsedResults"):
            return ket_qua["ParsedResults"][0]["ParsedText"].strip()
        return ""
    except Exception as e:
        return f"LỖI KẾT NỐI OCR: {str(e)}"

# Công cụ 2: Bộ lọc từ khóa bằng Rule-based (Regex) + Thuật toán thống kê YAKE
TU_NHIEU_SACH = [
    "nhà xuất bản", "nxb", "tái bản", "lần xuất bản", "giá bìa", "giá:",
    "vnd", "vnđ", "đồng", "mã vạch", "isbn", "công ty tnhh", "phát hành",
    "bản quyền", "tặng kèm", "bookmark", "best seller", "bestseller",
    "nhã nam", "kim đồng", "nxb trẻ", "văn học", "hội nhà văn", "alphabooks",
    "first news", "trí việt", "đinh tị", "skybooks", "bloom books", "dịch giả",
    "người dịch", "biên soạn", "sưu tầm", "in tại", "khổ sách"
]

def loc_tu_khoa_bang_tool(van_ban_tho: str) -> str:
    if not van_ban_tho or not van_ban_tho.strip():
        return ""

    # Giai đoạn A: Lọc bỏ các dòng chứa từ nhiễu hoặc chỉ chứa số/giá tiền
    cac_dong_sach = []
    for dong in van_ban_tho.splitlines():
        dong_clean = re.sub(r"\s+", " ", dong).strip()
        if len(dong_clean) < 2:
            continue

        dong_lower = dong_clean.lower()
        # Bỏ qua dòng chỉ toàn số, dấu câu hoặc ký hiệu tiền tệ
        if re.fullmatch(r"[\d\s.,đ₫kK/-]+", dong_lower):
            continue
        # Bỏ qua dòng chứa từ khóa nhiễu của ngành xuất bản
        if any(tu in dong_lower for tu in TU_NHIEU_SACH):
            continue

        cac_dong_sach.append(dong_clean)

    van_ban_da_loc = " . ".join(cac_dong_sach) if cac_dong_sach else van_ban_tho

    # Giai đoạn B: Dùng thuật toán thống kê YAKE trích xuất cụm từ quan trọng (n=3: tối đa 3 từ/cụm)
    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.7, top=2)
    keywords = kw_extractor.extract_keywords(van_ban_da_loc)

    # Lấy các cụm từ khóa có điểm số tốt nhất (YAKE xếp hạng từ thấp đến cao)
    tu_khoa_yake = [kw.strip() for kw, _score in keywords if kw.strip()]

    if tu_khoa_yake:
        # Gộp tối đa 2 cụm từ nổi bật nhất (thường là Tên sách + Tên tác giả)
        return " ".join(dict.fromkeys(tu_khoa_yake))

    return cac_dong_sach[0] if cac_dong_sach else van_ban_tho.strip()

# Công cụ 3: Tavily Search tìm kiếm thông tin sách
def tim_kiem_thong_tin_sach(tu_khoa, muc_dich):
    url = "https://api.tavily.com/search"
    tu_khoa_sach = tu_khoa if "sách" in tu_khoa.lower() else f"sách {tu_khoa}"
    cau_truy_van = f"{tu_khoa_sach} - {muc_dich}"
    
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": cau_truy_van,
        "search_depth": "basic",
        "max_results": 5,
        "exclude_domains": ["tiktok.com", "facebook.com", "youtube.com", "instagram.com"]
    }
    response = requests.post(url, json=payload)
    return response.json().get("results", [])

# ==========================================
# 4. GIAO DIỆN CHÍNH (MAIN UI)
# ==========================================
st.title("📚 Hệ thống Tra cứu Sách bằng OCR & Bộ lọc Thuật toán")
st.write("Tải lên hình ảnh bìa sách để trích xuất văn bản, lọc nhiễu bằng thuật toán thống kê và tìm kiếm thông tin.")

with st.container(border=True):
    uploaded_file = st.file_uploader(
        "📤 Chọn ảnh bìa sách (JPG, JPEG, PNG - dưới 1MB)",
        type=["jpg", "jpeg", "png"]
    )

if uploaded_file is not None:
    st.write("")
    col_anh, col_noi_dung = st.columns([1, 2.2], gap="large")
    
    with col_anh:
        with st.container(border=True):
            st.image(uploaded_file, caption="Ảnh bìa sách của bạn", use_container_width=True)
            
    with col_noi_dung:
        with st.container(border=True):
            muc_dich_tim_kiem = st.selectbox(
                "🎯 Chọn loại thông tin muốn tra cứu:",
                [
                    "Tổng quan & Tóm tắt nội dung sách",
                    "Review & Đánh giá từ độc giả",
                    "Thông tin Tác giả & Hoàn cảnh sáng tác",
                    "Nhà xuất bản, Giá bán & Nơi mua sách"
                ]
            )
            nut_tim_kiem = st.button("🔍 Quét chữ & Tìm kiếm ngay", type="primary", use_container_width=True)

        if nut_tim_kiem:
            with st.status("Đang xử lý dữ liệu qua 3 công cụ...", expanded=True) as status:
                st.write("👁️ Bước 1: Đang đọc chữ trên ảnh bằng OCR.space...")
                van_ban_tho = doc_chu_ocr_space(uploaded_file)
                
                tu_khoa = ""
                danh_sach_ket_qua = []
                
                if van_ban_tho and not van_ban_tho.startswith("LỖI"):
                    st.write("⚙️ Bước 2: Đang lọc nhiễu bằng Regex & trích xuất từ khóa bằng YAKE...")
                    tu_khoa = loc_tu_khoa_bang_tool(van_ban_tho)
                    
                    if tu_khoa:
                        st.write(f"🌐 Bước 3: Đang tìm kiếm thông tin cho từ khóa: **{tu_khoa}**")
                        danh_sach_ket_qua = tim_kiem_thong_tin_sach(tu_khoa, muc_dich_tim_kiem)
                
                status.update(label="Hoàn tất quy trình!", state="complete", expanded=False)

            tab1, tab2 = st.tabs(["📖 Kết quả Tra cứu Sách", "⚙️ Chi tiết OCR & Bộ lọc YAKE"])
            
            with tab1:
                if van_ban_tho.startswith("LỖI"):
                    st.error(van_ban_tho)
                elif tu_khoa:
                    # Cho phép người dùng tinh chỉnh lại từ khóa nếu YAKE bắt dính từ phụ
                    tu_khoa_hieu_chinh = st.text_input("Từ khóa tìm kiếm (có thể sửa lại nếu cần):", value=tu_khoa)
                    
                    if danh_sach_ket_qua:
                        for item in danh_sach_ket_qua:
                            ten_mien = urlparse(item['url']).netloc.replace("www.", "")
                            tieu_de_sach = lam_sach_van_ban(item.get('title', ''))
                            noi_dung_sach = lam_sach_van_ban(item.get('content', ''))
                            tom_tat_ngan = noi_dung_sach[:180] + "..." if len(noi_dung_sach) > 180 else noi_dung_sach
                            
                            with st.container(border=True):
                                st.markdown(f"""
                                    <div class="result-title"><a href="{item['url']}" target="_blank" style="text-decoration: none;">{tieu_de_sach}</a></div>
                                    <div class="result-domain">🌐 {ten_mien}</div>
                                    <p class="result-snippet">{tom_tat_ngan}</p>
                                """, unsafe_allow_html=True)
                                
                                if len(noi_dung_sach) > 180:
                                    with st.expander("Xem thêm trích đoạn"):
                                        st.markdown(f'<p class="result-snippet">{noi_dung_sach}</p>', unsafe_allow_html=True)
                    else:
                        st.warning("Không tìm thấy bài viết phù hợp. Hãy thử rút gọn từ khóa ở ô phía trên.")
                else:
                    st.error("Không đọc được chữ từ ảnh này. Vui lòng thử ảnh rõ nét hơn.")

            with tab2:
                st.markdown("**1. Văn bản thô từ OCR.space:**")
                st.text_area("Văn bản OCR:", value=van_ban_tho, height=120, label_visibility="collapsed")
                
                st.markdown("**2. Từ khóa trích xuất bằng Regex + YAKE (Không AI):**")
                st.code(tu_khoa, language="text")
                st.caption("Thuật toán đã tự động loại bỏ các dòng chứa tên nhà xuất bản, giá tiền, mã vạch và xếp hạng cụm từ nổi bật.")
else:
    st.info("👆 Hãy tải lên một bức ảnh bìa sách để kiểm thử hệ thống!")
