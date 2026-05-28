import streamlit as st
import requests
import json
from PIL import Image
import io
import base64

# 后端地址统一为 127.0.0.1
BACKEND_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="HotVideo Forge", layout="wide")
st.markdown("<h1 style='font-weight:400;'>HotVideo Forge — 热点视频智能创作</h1>", unsafe_allow_html=True)

# ========== 深色主题 + 弹窗 CSS ==========
st.markdown("""
<style>
    .stApp { background-color: #0E1117; color: #FFFFFF; }
    .main .block-container { padding-top: 2rem; padding-bottom: 1rem; }
    [data-testid="stSidebar"] { background-color: #161A1F; }
    [data-testid="stSidebar"] * { color: #D1D5DB !important; }
    .stButton > button {
        background-color: #1F2937; color: #D1D5DB; border: 1px solid #374151; border-radius: 8px; padding: 0.4rem 1rem;
    }
    .stButton > button:hover { background-color: #2563EB; color: #FFFFFF; border-color: #2563EB; }
    .cover-card { background-color: #1F2937; border-radius: 12px; padding: 1.2rem; border: 1px solid #374151; margin-bottom: 1.5rem; }
    .cover-title { font-size: 20px; font-weight: 600; margin-bottom: 0.5rem; color: #FFFFFF; }
    .cover-tag { background-color: #2563EB; color: #FFFFFF; padding: 2px 10px; border-radius: 4px; font-size: 13px; display: inline-block; margin-right: 6px; }
    .divider { border-bottom: 1px solid #374151; margin: 1.5rem 0; }
    .placeholder-box {
        width: 120px; height: 120px; background-color: #374151; border-radius: 8px;
        display: flex; align-items: center; justify-content: center; color: #9CA3AF; font-size: 14px;
    }
    .modal-overlay {
        position: fixed; top: 0; left: 0; width: 100%; height: 100%;
        background-color: rgba(0,0,0,0.85); display: flex; justify-content: center; align-items: center; z-index: 9999;
    }
    .modal-image { max-width: 85vw; max-height: 85vh; border-radius: 12px; }
    .modal-close {
        position: absolute; top: 20px; right: 30px; color: white; font-size: 40px;
        cursor: pointer; background: rgba(0,0,0,0.5); width: 40px; height: 40px;
        border-radius: 50%; display: flex; align-items: center; justify-content: center;
    }
</style>
<script>
function hideModal() { var overlay = document.getElementById('modalOverlay'); if (overlay) overlay.style.display = 'none'; }
</script>
""", unsafe_allow_html=True)

# ========== 平台缓存 ==========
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

# ========== 全局状态 ==========
if "cover_history" not in st.session_state:
    st.session_state.cover_history = []
if "modal_image" not in st.session_state:
    st.session_state.modal_image = None
if "hot_news" not in st.session_state:
    st.session_state.hot_news = []
if "classify_history" not in st.session_state:
    st.session_state.classify_history = []

# ========== 弹窗渲染 ==========
if st.session_state.modal_image:
    modal_html = f"""
    <div id="modalOverlay" class="modal-overlay" onclick="hideModal()">
        <div class="modal-close" onclick="hideModal()">×</div>
        <img class="modal-image" src="{st.session_state.modal_image}">
    </div>
    """
    st.markdown(modal_html, unsafe_allow_html=True)
    if st.button("关闭弹窗", key="close_modal"):
        st.session_state.modal_image = None
        st.rerun()

# ========== 侧边栏模式选择 ==========
st.sidebar.header("功能选择")
mode = st.sidebar.radio("选择创作模式", ["文生图（AI生成封面）", "图像分类（深度学习）"])

# ========== 模式一：文生图 ==========
if mode == "文生图（AI生成封面）":
    st.sidebar.header("热点配置")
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

    has_selected = "selected_hot" in st.session_state
    has_generated = "generated_data" in st.session_state
    selected_hot = st.session_state.get("selected_hot")

    if has_selected:
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"**当前热点：** {selected_hot['title']}")
            if selected_hot.get("summary"):
                st.caption(selected_hot["summary"])
        with col2:
            if st.button("更换热点"):
                for k in ["selected_hot", "generated_data", "cover_history"]:
                    st.session_state.pop(k, None)
                st.rerun()
        with st.expander("展开所有热点"):
            st.subheader("实时热搜")
            for idx, item in enumerate(st.session_state.hot_news):
                if st.button(f"{idx+1}. {item['title']}", key=f"hot_expand_{idx}"):
                    st.session_state.selected_hot = item
                    st.session_state.pop("generated_data", None)
                    st.session_state.cover_history = []
                    st.rerun()
    else:
        st.subheader("实时热搜")
        if not st.session_state.hot_news:
            st.info("请点击侧边栏「刷新热点」")
        else:
            for idx, item in enumerate(st.session_state.hot_news):
                if st.button(f"{idx+1}. {item['title']}", key=f"hot_{idx}"):
                    st.session_state.selected_hot = item
                    st.rerun()

    if has_selected and selected_hot:
        st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
        hot = selected_hot
        col1, col2 = st.columns([2,1])
        with col1:
            platform = st.selectbox("目标平台", ["抖音", "B站", "小红书", "微博"])
        with col2:
            gen_clicked = st.button("生成文案与脚本")
        if gen_clicked:
            with st.spinner("DeepSeek 创作中..."):
                resp = requests.post(f"{BACKEND_URL}/api/generate-content", json={
                    "hot_title": hot["title"],
                    "hot_summary": hot.get("summary",""),
                    "platform": platform
                }, timeout=120)
                if resp.status_code == 200:
                    st.session_state.generated_data = resp.json()
                    st.session_state.cover_history = []
                    st.rerun()
                else:
                    st.error("生成失败")
        if has_generated:
            data = st.session_state.generated_data
            cw = data["copywriting"]
            sc = data["script"]
            st.markdown("<div class='cover-card'>", unsafe_allow_html=True)
            st.markdown("**生成历史**")
            if st.session_state.cover_history:
                thumbs = st.session_state.cover_history
                for i in range(0, len(thumbs), 5):
                    cols = st.columns(min(5, len(thumbs)-i))
                    for j, url in enumerate(thumbs[i:i+5]):
                        with cols[j]:
                            st.image(url, width=120)
                            if st.button(f"🔍 放大", key=f"view_{i+j}"):
                                st.session_state.modal_image = url
                                st.rerun()
            else:
                st.markdown("<div class='placeholder-box'>暂无生成图片</div>", unsafe_allow_html=True)

            img_prompt_key = "cover_img_prompt"
            if img_prompt_key not in st.session_state:
                st.session_state[img_prompt_key] = f"{cw['title']}，视频封面，高清，吸引眼球"
            img_prompt = st.text_input("图片提示词", key=img_prompt_key)
            if st.button("生成封面图片"):
                if not st.session_state[img_prompt_key].strip():
                    st.warning("请输入提示词")
                else:
                    with st.spinner("魔搭生成中..."):
                        try:
                            img_resp = requests.post(f"{BACKEND_URL}/api/generate-image", json={
                                "prompt": st.session_state[img_prompt_key],
                                "size": "1024x1024"
                            }, timeout=60)
                            if img_resp.status_code == 200:
                                new_url = img_resp.json()["url"]
                                st.session_state.cover_history.append(new_url)
                            else:
                                st.error(f"失败: {img_resp.text}")
                        except Exception as e:
                            st.error(f"异常: {e}")
                    st.rerun()
            st.markdown(f"<div class='cover-title'>{cw['title']}</div>", unsafe_allow_html=True)
            tags_html = "".join([f"<span class='cover-tag'>{tag}</span>" for tag in cw["tags"]])
            st.markdown(f"<div>{tags_html}</div>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

            st.subheader("文案正文")
            st.write(cw["body"])
            with st.expander("编辑/优化文案"):
                instr = st.text_input("优化指令", key="ref_cw")
                if st.button("优化文案"):
                    ref_resp = requests.post(f"{BACKEND_URL}/api/refine", json={
                        "current_json": json.dumps(cw),
                        "instruction": instr,
                        "type": "copywriting"
                    }, timeout=60)
                    if ref_resp.status_code == 200:
                        st.session_state.generated_data["copywriting"] = ref_resp.json()
                        st.rerun()
                    else:
                        st.error("优化失败")
            st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
            st.subheader("分镜脚本")
            for scene in sc["scenes"]:
                st.markdown(f"**场景 {scene['scene_id']}** ({scene['start']}s-{scene['end']}s)")
                st.markdown(f"*旁白*：{scene['narration']}")
                st.markdown(f"*画面*：{scene['visual']}")
                st.markdown("---")
            with st.expander("编辑/优化分镜脚本"):
                instr_sc = st.text_input("优化指令", key="ref_sc")
                if st.button("优化脚本"):
                    ref_resp = requests.post(f"{BACKEND_URL}/api/refine", json={
                        "current_json": json.dumps(sc),
                        "instruction": instr_sc,
                        "type": "script"
                    }, timeout=60)
                    if ref_resp.status_code == 200:
                        st.session_state.generated_data["script"] = ref_resp.json()
                        st.rerun()
                    else:
                        st.error("优化失败")

# ========== 模式二：图像分类 ==========
else:
    st.header("🔍 图像分类 · 深度学习 (ResNet18)")
    st.markdown("上传一张图片，模型将识别出最可能的5个类别及其置信度。")

    col1, col2 = st.columns([1, 1])
    with col1:
        uploaded_file = st.file_uploader("选择图片", type=["jpg", "jpeg", "png"])
        if uploaded_file:
            image = Image.open(uploaded_file)
            st.image(image, caption="原图", width='stretch')
    with col2:
        top_k = st.slider("显示最可能的类别数", min_value=1, max_value=10, value=5)
        if st.button("🚀 开始识别", type="primary"):
            if uploaded_file is None:
                st.warning("请先上传图片")
            else:
                with st.spinner("深度学习模型推理中，请稍候..."):
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    data = {"top_k": top_k}
                    try:
                        resp = requests.post(f"{BACKEND_URL}/api/classify", files=files, data=data)
                        if resp.status_code == 200:
                            result = resp.json()
                            st.success("识别成功！")
                            st.subheader("📊 分类结果")
                            for pred in result["predictions"]:
                                st.write(f"**{pred['label']}** : `{pred['confidence']:.2%}`")
                            # 保存到历史
                            st.session_state.classify_history.append({
                                "image_bytes": uploaded_file.getvalue(),
                                "predictions": result["predictions"]
                            })
                        else:
                            st.error(f"识别失败: {resp.text}")
                    except Exception as e:
                        st.error(f"请求异常: {e}")

    # 显示历史记录
    if st.session_state.classify_history:
        st.markdown("---")
        st.subheader("📜 识别历史")
        for i, record in enumerate(st.session_state.classify_history[-4:]):
            with st.expander(f"记录 {len(st.session_state.classify_history)-i}"):
                img = Image.open(io.BytesIO(record["image_bytes"]))
                st.image(img, width=200)
                for pred in record["predictions"][:3]:
                    st.write(f"**{pred['label']}** : {pred['confidence']:.2%}")