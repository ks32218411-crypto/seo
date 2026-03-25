import streamlit as st
import os
from processor import process_broll_job, ensure_nltk_data

# 페이지 환경 세팅 (클라우드 환경 대응)
st.set_page_config(page_title="AI B-Roll Auto Studio", page_icon="🎞️", layout="centered")

@st.cache_resource
def load_models():
    # 서버 기동 시 최초 1회 자연어 모델을 컨테이너에 로드
    ensure_nltk_data()

load_models()

st.title("🎞️ AI 인서트 영상(B-Roll) 검색기")
st.markdown("""
자막이나 대본 텍스트를 붙여넣으세요. AI가 문장을 읽고 맥락을 해석한 뒤, 
Pexels에서 **저작권이 없는 무료 상업용 고화질 인서트 영상**들을 알아서 공수해 ZIP 파일로 압축해 드립니다.
(이 웹 서비스는 어떠한 영상도 영구 저장하지 않는 임시 메모리 기반 클라우드 툴입니다)
""")

# 1. API Key 서버 고정값 사용 (사용자 입력창 제거)
# 클라우드 배포 시 Streamlit Dashboard의 Settings -> Secrets에 아래 키를 등록하시면 됩니다.
try:
    api_key = st.secrets["PEXELS_API_KEY"]
except:
    # 로컬 테스트용이거나 Secrets가 없을 때 기본값
    api_key = os.environ.get("PEXELS_API_KEY", "여기에_본인의_API_키를_넣으셔도_됩니다")

# 2. 비율 선택
orientation = st.selectbox("📹 원하시는 영상 비율 포맷", ["가로형 (유튜브 16:9 롱폼)", "세로형 (쇼츠/릴스 9:16)"])
ori_map = {"가로형 (유튜브 16:9 롱폼)": "landscape", "세로형 (쇼츠/릴스 9:16)": "portrait"}

# 3. 텍스트 입력부
script_text = st.text_area(
    "✍️ 추출할 텍스트 입력창 (한 줄이 1개의 컷이 됩니다)", 
    height=200, 
    placeholder="[예시 형식]\n오늘 날씨가 너무 맑고 화창하네요.\n모닝 커피를 마시며 하루를 시작합니다.\n드론으로 바라본 웅장한 도시의 전경입니다."
)

if st.button("🚀 AI 분석 및 영상 추출 시작!", use_container_width=True, type="primary"):
    if not api_key or api_key == "여기에_본인의_API_키를_넣으셔도_됩니다":
        st.error("서버에 API Key가 세팅되지 않았습니다. (개발자 설정 필요)")
        st.stop()
        
    lines = [l.strip() for l in script_text.split('\n') if l.strip()]
    if not lines:
        st.error("분석할 대본이나 자막을 최소 한 줄이라도 넣어주세요.")
        st.stop()
        
    # 터미널 창을 대체할 실시간 로깅 창
    log_area = st.empty()
    logs = []
    
    def log_print(msg):
        logs.append(msg)
        # 10줄만 순환해서 보여주는 깔끔한 시각 효과
        view_logs = "\n".join(logs[-10:])
        log_area.code(view_logs, language="text")
        
    zip_result = None
    
    with st.spinner("AI가 영상을 긁어모으고 있습니다. (클라우드 네트워크 상태에 따라 15~60초 소요)"):
        try:
            zip_result = process_broll_job(api_key, lines, ori_map[orientation], log_print)
            st.success("작업이 퍼펙트하게 완료되었습니다!")
        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")
            
    # 서버 메모리에 저장된 ZIP 파일을 클라이언트에게 단일 버튼으로 배급
    if zip_result and os.path.exists(zip_result):
        with open(zip_result, "rb") as fp:
            st.download_button(
                label="📦 지금 바로 내 컴퓨터로 다운로드 (.zip)",
                data=fp,
                file_name="AI_B-Roll_Package.zip",
                mime="application/zip",
                type="primary",
                use_container_width=True
            )
            
st.divider()
st.caption("Powered by Streamlit Community Cloud Architecture")
