import streamlit as st
import os
import pandas as pd
from processor import extract_keyword, download_and_zip_brolls, ensure_nltk_data, clean_text

st.set_page_config(page_title="AI B-Roll Cloud PRO", page_icon="🎞️", layout="wide")

@st.cache_resource
def load_models():
    ensure_nltk_data()

load_models()

# Streamlit 커뮤니티 클라우드의 보안 Secrets 세팅에서 API Key를 유동적으로 캡처
try:
    api_key = st.secrets["PEXELS_API_KEY"]
except:
    api_key = os.environ.get("PEXELS_API_KEY", "")
    
st.title("🎞️ AI 인서트(B-Roll) 검색기 PRO (Web Edition)")
st.markdown("""
**[가장 강력한 클라우드 전용 버전을 경험하세요!]**  
프리미어용 SRT 자막 파일 하나만 던져주면 AI가 문맥을 뜯어서 가장 알맞은 저작권 무료 영상을 착착 가져옵니다. 
직접 영단어 키워드를 **'엑셀처럼 수정'**하고, 웹상에서 **'실시간으로 모니터링'** 할 수 있습니다.😎
""")

# 세션 상태(페이지가 리렌더링되어도 날아가지 않는 임시 지능 메모리) 초기화
if "step" not in st.session_state:
    st.session_state.step = 1
if "broll_data" not in st.session_state:
    st.session_state.broll_data = []
if "zip_path" not in st.session_state:
    st.session_state.zip_path = None
if "video_paths" not in st.session_state:
    st.session_state.video_paths = []

# ==========================================
# [Step 1] 데이터 인젝션 및 AI 뇌가동(NLP)
# ==========================================
if st.session_state.step == 1:
    st.subheader("💡 1단계: 어떤 영상에 끼워 넣을 대본인가요?")
    
    col1, col2 = st.columns(2)
    with col1:
        uploaded_file = st.file_uploader("📥 [추천] 편집하던 자막 (.srt / .txt) 파일을 마우스로 쭉 끌어서 놓으세요!", type=["srt", "txt"])
    with col2:
        orientation = st.selectbox("📹 찾아올 무료 영상 비율 타겟", ["가로형 (유튜브 16:9 롱폼)", "세로형 (쇼츠/릴스 9:16)"])
        st.session_state.ori_map = "landscape" if "가로" in orientation else "portrait"
        
    script_text = st.text_area(
        "✍️ 아니면 여기에 추출할 텍스트를 바로 적으세요 (한 줄이 1개의 영상 컷이 됩니다)", 
        height=150,
        placeholder="오늘 처음으로 서울로 배낭여행을 왔습니다.\n푸른 하늘과 높은 고층 빌딩들이 아주 인상적이네요.\n길거리에 지나가는 다양한 사람들의 모습이 멋집니다."
    )
    
    if st.button("🚀 AI 언어분석 엔진(NLP)에 데이터 넣기", type="primary", use_container_width=True):
        raw_lines = []
        if uploaded_file:
            # 텍스트 추출 로직 (가벼운 srt 정규화 생략 방식)
            content = uploaded_file.read().decode("utf-8")
            for chunk in content.split('\n\n'):
                parts = chunk.split('\n')
                if len(parts) >= 3:
                    raw_lines.append(" ".join(parts[2:]))
                else:
                    raw_lines.extend(parts)
        elif script_text:
            raw_lines = script_text.split('\n')
            
        lines = [clean_text(l) for l in raw_lines if clean_text(l)]
        
        if not lines:
            st.error("분석할 대본이나 자막을 넣어주세요. (줄바꿈 필수)")
            st.stop()
            
        with st.spinner("AI가 입력된 문맥을 독해하고, 미국 Pexels 서버가 이해할 수 있는 영어 핵심 명사형(Nouns) 토큰을 추출 중입니다..."):
            extracted = []
            # 비용 폭탄 & 멈춤 방지를 위해 최대 25줄로 Limit
            for i, line in enumerate(lines[:25]): 
                kw = extract_keyword(line)
                extracted.append({"인덱스": i+1, "대본(문맥)": line, "AI 통역 키워드": kw})
            
            st.session_state.broll_data = extracted
            st.session_state.step = 2
            st.rerun()

# ==========================================
# [Step 2] 추출된 키워드 인간 개입(Override) 및 API 발진
# ==========================================
elif st.session_state.step == 2:
    st.subheader("🛠️ 2단계: 키워드 미세 조정실 (Control Tower)")
    st.info("💡 우측의 **'AI 통역 키워드'** 열(Column)을 마우스로 더블 클릭해 보세요! 마음에 안 드는 검색어는 사람이 직접 바꿀 수 있습니다.")
    
    df = pd.DataFrame(st.session_state.broll_data)
    # 엑셀처럼 사용자가 마음대로 조작할 수 있는 엄청난 컴포넌트!
    edited_df = st.data_editor(df, use_container_width=True, hide_index=True)
    
    col1, col2 = st.columns([1, 4])
    with col1:
        # 뒤로가기 대신 스텝 초기화
        if st.button("🔄 뒤로가기", use_container_width=True):
            st.session_state.step = 1
            st.rerun()
    with col2:
        if st.button("🎬 3단계: 조율된 키워드대로 클라우드 로봇 출격! (다운로드 실시)", type="primary", use_container_width=True):
            if not api_key:
                st.error("Pexels API Key가 서버 설정(Secrets)에 등록되어 있지 않습니다. 개발자에게 문의하세요.")
                st.stop()
                
            # Pandas DataForm을 다시 Dictionary로 컨버팅하여 프로세서에 주입
            final_keywords = []
            for _, row in edited_df.iterrows():
                final_keywords.append({
                    "index": int(row["인덱스"]),
                    "keyword": row["AI 통역 키워드"],
                    "line": row["대본(문맥)"]
                })
                
            log_area = st.empty()
            logs = []
            def log_print(msg):
                logs.append(msg)
                log_area.code("\n".join(logs[-8:]), language="text")
                
            with st.spinner("미니언 로봇들이 Pexels 본 서버에서 초고속 영상 스트리밍 데이터를 훔쳐 담는 중입니다..."):
                try:
                    video_paths, zip_path = download_and_zip_brolls(
                        api_key, 
                        final_keywords, 
                        st.session_state.ori_map, 
                        log_print
                    )
                    st.session_state.video_paths = video_paths
                    st.session_state.zip_path = zip_path
                    st.session_state.step = 3
                    st.rerun()
                except Exception as e:
                    st.error(f"치명적 오류 발생: {e}")

# ==========================================
# [Step 3] 브라우저 내장 VOD 모니터링 & ZIP Export
# ==========================================
elif st.session_state.step == 3:
    st.success("🎉 모든 영상의 적재 및 서버측 로컬 렌더링이 완료되었습니다!")
    
    # 엄청난 SaaS 경험: 압축 패키지를 클릭 한방에
    with open(st.session_state.zip_path, "rb") as fp:
        st.download_button(
            label="📦 AI B-Roll 패키지 무손실 다운로드 (.zip)",
            data=fp,
            file_name="AI_B-Roll_Cloud_Edition.zip",
            mime="application/zip",
            type="primary",
            use_container_width=True
        )
        
    st.markdown("### 🖥️ 획득한 비디오 실시간 모니터 시스템")
    st.caption("아래 플레이어의 ▷버튼을 눌러 영상을 미리 재생해 보세요! 마음에 들지 않으면 왼쪽 아래 '새로 만들기'를 클릭하세요.")
    
    cols = st.columns(3)
    for i, vp in enumerate(st.session_state.video_paths):
        c = cols[i % 3]
        with c:
            with st.container(border=True):
                # 로컬에 떨어진 mp4를 웹의 <video> 태그로 즉시 파이핑(Piping)
                st.video(vp)
                st.caption(f"📁 Source: {os.path.basename(vp)}")
                
    st.write("")            
    if st.button("🔄 전체 데이터 포맷 후 새로 만들기", use_container_width=False):
        st.session_state.step = 1
        st.session_state.broll_data = []
        st.session_state.zip_path = None
        st.session_state.video_paths = []
        st.rerun()
