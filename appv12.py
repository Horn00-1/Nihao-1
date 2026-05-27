import streamlit as st
import requests
import json

BACKEND_URL = "http://localhost:8000"

st.set_page_config(page_title="HotVideo Forge", layout="wide")
st.markdown("<h1 style='font-weight:400;'>HotVideo Forge — 热点视频智能创作</h1>", unsafe_allow_html=True)

# ========== 深色主题 CSS + 弹窗样式 ==========
st.markdown("""
<style>
    .stApp { background-color: #0E1117; color: #FFFFFF; }
    .main .block-container { padding-top: 2rem; padding-bottom: 1rem; }
    [data-testid="stSidebar"] { background-color: #161A1F; }
    [data-testid="stSidebar"] * { color: #D1D5DB !important; }
    div[data-baseweb="tag"] { background-color: #2563EB !important; border-radius: 6px !important; color: #FFFFFF !important; }
    div[data-baseweb="select"] > div { background-color: #1F2937 !important; border: 1px solid #374151 !important; border-radius: 8px !important; }
    .stButton > button {
        background-color: #1F2937; color: #D1D5DB; border: 1px solid #374151; border-radius: 8px; padding: 0.4rem 1rem; transition: all 0.2s;
    }
    .stButton > button:hover { background-color: #2563EB; color: #FFFFFF; border-color: #2563EB; }
    .stSelectbox > div > div { background-color: #1F2937 !important; border: 1px solid #374151 !important; border-radius: 8px !important; }
    .cover-card { background-color: #1F2937; border-radius: 12px; padding: 1.2rem; border: 1px solid #374151; margin-bottom: 1.5rem; }
    .cover-title { font-size: 20px; font-weight: 600; margin-bottom: 0.5rem; color: #FFFFFF; }
    .cover-tag { background-color: #2563EB; color: #FFFFFF; padding: 2px 10px; border-radius: 4px; font-size: 13px; display: inline-block; margin-right: 6px; }
    .divider { border-bottom: 1px solid #374151; margin: 1.5rem 0; }
    .error-msg { background-color: #7F1D1D; color: #FECACA; padding: 8px; border-radius: 6px; margin-bottom: 10px; }

    /* 缩略图行样式 */
    .thumbnail-row {
        display: flex;
        overflow-x: auto;
        gap: 16px;
        padding: 10px 0;
        margin-bottom: 20px;
    }
    .thumbnail-item {
        flex: 0 0 auto;
        width: 120px;
        border-radius: 8px;
        border: 2px solid #374151;
        background-color: #1F2937;
        overflow: hidden;
    }
    .thumbnail-img {
        width: 100%;
        height: 120px;
        object-fit: cover;
        border-radius: 6px;
    }
    .placeholder-box {
        width: 120px;
        height: 120px;
        background-color: #374151;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #9CA3AF;
        font-size: 14px;
        text-align: center;
        flex: 0 0 auto;
    }

    /* 弹窗遮罩层 */
    .modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-color: rgba(0,0,0,0.85);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 9999;
    }
    .modal-image {
        max-width: 85vw;
        max-height: 85vh;
        width: auto;
        height: auto;
        object-fit: contain;
        border-radius: 12px;
        box-shadow: 0 8px 20px rgba(0,0,0,0.3);
    }
    .modal-close {
        position: absolute;
        top: 20px;
        right: 30px;
        color: white;
        font-size: 40px;
        font-weight: bold;
        cursor: pointer;
        background: rgba(0,0,0,0.5);
        width: 40px;
        height: 40px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 10000;
    }
    .modal-close:hover {
        background: rgba(255,255,255,0.2);
    }
</style>

<script>
function hideModal() {
    var overlay = document.getElementById('modalOverlay');
    if (overlay) overlay.style.display = 'none';
}
</script>
""", unsafe_allow_html=True)


# ========== 缓存平台列表 ==========
@st.cache_data(ttl=600)
def load_platforms():
    try:
        resp = requests.get(f"{BACKEND_URL}/api/platforms", timeout=5)
        if resp.status_code == 200:
            return resp.json()
    except:
        pass
    return [
        {"name": "微博", "key": "weibo"}, {"name": "知乎", "key": "zhihu"}, {"name": "百度", "key": "baidu"},
        {"name": "B站", "key": "bilibili"}, {"name": "抖音", "key": "douyin"}, {"name": "头条", "key": "toutiao"},
        {"name": "36氪", "key": "36kr"}, {"name": "虎扑", "key": "hupu"},
    ]


platforms_data = load_platforms()
name_to_key = {p["name"]: p["key"] for p in platforms_data}

# ========== 侧边栏 ==========
st.sidebar.header("配置")
selected_names = st.sidebar.multiselect("选择热点平台", [p["name"] for p in platforms_data], default=["微博", "百度"])
if st.sidebar.button("刷新热点"):
    keys = [name_to_key[n] for n in selected_names if n in name_to_key]
    params = {"platform_keys": ",".join(keys), "limit": 10}
    try:
        resp = requests.get(f"{BACKEND_URL}/api/hot-news", params=params, timeout=10)
        if resp.status_code == 200:
            st.session_state.hot_news = resp.json()
        else:
            st.sidebar.error("热点获取失败")
    except Exception as e:
        st.sidebar.error(f"请求失败: {e}")

if "hot_news" not in st.session_state:
    st.session_state.hot_news = []

# ========== 初始化图片历史 & 弹窗状态 ==========
if "cover_history" not in st.session_state:
    st.session_state.cover_history = []
if "modal_image" not in st.session_state:
    st.session_state.modal_image = None

# ========== 弹窗渲染（如果 modal_image 有值） ==========
if st.session_state.modal_image:
    modal_html = f"""
    <div id="modalOverlay" class="modal-overlay" onclick="hideModal()">
        <div class="modal-close" onclick="hideModal()">×</div>
        <img class="modal-image" src="{st.session_state.modal_image}" alt="大图">
    </div>
    """
    st.markdown(modal_html, unsafe_allow_html=True)
    # 提供 Streamlit 关闭按钮（确保彻底清除状态）
    if st.button("关闭弹窗", key="close_modal_btn"):
        st.session_state.modal_image = None
        st.rerun()

# ========== 主区域 ==========
has_selected = "selected_hot" in st.session_state
has_generated = "generated_data" in st.session_state
selected_hot = st.session_state.get("selected_hot")

# ---- 热点选择区 ----
hot_container = st.container()
with hot_container:
    if has_selected:
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"**当前热点：** {selected_hot['title']}")
            if selected_hot.get("summary"):
                st.caption(selected_hot["summary"])
        with col2:
            if st.button("更换热点"):
                st.session_state.pop("selected_hot")
                st.session_state.pop("generated_data", None)
                st.session_state.cover_history = []
                st.session_state.modal_image = None
                st.rerun()
        with st.expander("展开所有热点"):
            st.subheader("实时热搜")
            for idx, item in enumerate(st.session_state.hot_news):
                if st.button(f"{idx + 1}. {item['title']}", key=f"hot_expand_{idx}"):
                    st.session_state.selected_hot = item
                    st.session_state.pop("generated_data", None)
                    st.session_state.cover_history = []
                    st.session_state.modal_image = None
                    st.rerun()
    else:
        st.subheader("实时热搜")
        if not st.session_state.hot_news:
            st.info("请点击侧边栏「刷新热点」")
        else:
            for idx, item in enumerate(st.session_state.hot_news):
                if st.button(f"{idx + 1}. {item['title']}", key=f"hot_{idx}"):
                    st.session_state.selected_hot = item
                    st.rerun()

# ---- 内容创作区 ----
if has_selected:
    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
    hot = selected_hot

    col1, col2 = st.columns([2, 1])
    with col1:
        platform = st.selectbox("目标平台", ["抖音", "B站", "小红书", "微博"], key="platform")
    with col2:
        gen_clicked = st.button("生成文案与脚本")

    if gen_clicked:
        with st.spinner("DeepSeek 创作中..."):
            resp = requests.post(f"{BACKEND_URL}/api/generate-content", json={
                "hot_title": hot["title"],
                "hot_summary": hot.get("summary", ""),
                "platform": platform
            }, timeout=120)
            if resp.status_code == 200:
                st.session_state.generated_data = resp.json()
                st.session_state.cover_history = []
                st.session_state.modal_image = None
                st.rerun()
            else:
                st.error("生成失败")

    if has_generated:
        data = st.session_state.generated_data
        cw = data["copywriting"]
        sc = data["script"]

        st.markdown("<div class='cover-card'>", unsafe_allow_html=True)

        # ===== 缩略图行（带放大按钮） =====
        st.markdown("**生成历史**")
        if st.session_state.cover_history:
            thumbs = st.session_state.cover_history
            cols_per_row = 5
            rows = [thumbs[i:i + cols_per_row] for i in range(0, len(thumbs), cols_per_row)]
            for row in rows:
                cols = st.columns(len(row))
                for idx, url in enumerate(row):
                    with cols[idx]:
                        # 缩略图：固定宽度120，不再使用 use_column_width
                        st.image(url, width=120)
                        if st.button(f"🔍 放大", key=f"view_{thumbs.index(url)}"):
                            st.session_state.modal_image = url
                            st.rerun()
        else:
            st.markdown(
                "<div class='placeholder-box'>暂无生成图片</div>",
                unsafe_allow_html=True
            )

        # ===== 图片生成控件 =====
        img_prompt_key = "cover_img_prompt"
        if img_prompt_key not in st.session_state:
            st.session_state[img_prompt_key] = f"{cw['title']}，视频封面，高清，吸引眼球"

        img_prompt = st.text_input("图片提示词", key=img_prompt_key)

        if st.button("生成封面图片", key="gen_img_btn"):
            if not st.session_state[img_prompt_key].strip():
                st.warning("请输入图片提示词")
            else:
                with st.spinner("魔搭 Z-Image-Turbo 生成中..."):
                    try:
                        img_resp = requests.post(
                            f"{BACKEND_URL}/api/generate-image",
                            json={"prompt": st.session_state[img_prompt_key], "size": "1024x1024"},
                            timeout=60
                        )
                        if img_resp.status_code == 200:
                            new_url = img_resp.json()["url"]
                            st.session_state.cover_history.append(new_url)
                        else:
                            error_detail = img_resp.json().get("detail", "未知错误")
                            st.error(f"图片生成失败 (HTTP {img_resp.status_code}): {error_detail}")
                    except Exception as e:
                        st.error(f"请求异常: {str(e)}")
                st.rerun()

        # 封面文字信息
        st.markdown(f"<div class='cover-title'>{cw['title']}</div>", unsafe_allow_html=True)
        tags_html = "".join([f"<span class='cover-tag'>{tag}</span>" for tag in cw["tags"]])
        st.markdown(f"<div>{tags_html}</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # ===== 文案区域 =====
        st.subheader("文案正文")
        st.write(cw["body"])
        with st.expander("编辑/优化文案", expanded=False):
            ref_cw_instruction = st.text_input("优化指令（例如：让语气更幽默，加入疑问句）", key="ref_cw_instr")
            if st.button("优化文案", key="ref_cw_btn"):
                with st.spinner("优化中..."):
                    ref_resp = requests.post(f"{BACKEND_URL}/api/refine", json={
                        "current_json": json.dumps(cw),
                        "instruction": ref_cw_instruction,
                        "type": "copywriting"
                    }, timeout=60)
                    if ref_resp.status_code == 200:
                        new_cw = ref_resp.json()
                        st.session_state.generated_data["copywriting"] = new_cw
                        st.session_state.cover_history = []
                        st.session_state.modal_image = None
                        st.rerun()
                    else:
                        st.error("优化失败")

        st.markdown("<div class='divider'></div>", unsafe_allow_html=True)

        # ===== 分镜脚本区域 =====
        st.subheader("分镜脚本")
        for i, scene in enumerate(sc["scenes"]):
            st.markdown(f"**场景 {scene['scene_id']}**  ({scene['start']}s - {scene['end']}s)")
            st.markdown(f"*旁白*：{scene['narration']}")
            st.markdown(f"*画面*：{scene['visual']}")
            if i != len(sc["scenes"]) - 1:
                st.markdown("---")
        with st.expander("编辑/优化分镜脚本", expanded=False):
            ref_sc_instruction = st.text_input("优化指令（例如：增加特写镜头，调整场景节奏）", key="ref_sc_instr")
            if st.button("优化脚本", key="ref_sc_btn"):
                with st.spinner("优化中..."):
                    ref_resp = requests.post(f"{BACKEND_URL}/api/refine", json={
                        "current_json": json.dumps(sc),
                        "instruction": ref_sc_instruction,
                        "type": "script"
                    }, timeout=60)
                    if ref_resp.status_code == 200:
                        new_sc = ref_resp.json()
                        st.session_state.generated_data["script"] = new_sc
                        st.rerun()
                    else:
                        st.error("优化失败")