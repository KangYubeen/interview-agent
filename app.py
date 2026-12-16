import streamlit as st
from analyze import analyze
from interview import (PERSONAS, make_question, evaluate, make_report,
                       panel_meeting, rewrite_answer)

st.set_page_config(page_title="불취업시장 탈출기", page_icon=":material/local_fire_department:",
                   layout="centered")

st.markdown("""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.css');
html, body, [class*="css"], .stMarkdown, button, textarea, input {
  font-family: 'Pretendard', 'Malgun Gothic', sans-serif !important;
}
.block-container {max-width: 820px; padding-top: 4rem;}
@keyframes fadeUp {from {opacity: 0; transform: translateY(8px);} to {opacity: 1; transform: none;}}
.hero {background: #17181F; border-radius: 18px; padding: 30px 34px; margin-bottom: 1.4rem;
       animation: fadeUp .5s ease both;}
.hero-tag {color: #FF5A36; font-size: .85rem; font-weight: 700; letter-spacing: .08em; margin-bottom: 6px;}
.hero-title {color: #fff; font-size: 2.2rem; font-weight: 800; line-height: 1.35; margin: 0;}
.hero-sub {color: #A9ADBF; margin: .5rem 0 0 0; font-size: 1rem;}
.persona-card {border: 1px solid #e5e7eb; border-radius: 14px; padding: 16px; height: 100%;
               background: #fff; transition: transform .2s ease, box-shadow .2s ease;}
.persona-card:hover {transform: translateY(-3px); box-shadow: 0 8px 20px rgba(23,24,31,.10);}
.dot {display: inline-flex; align-items: center; justify-content: center; width: 34px; height: 34px;
      border-radius: 50%; color: #fff; font-weight: 700; margin-bottom: 8px;}
.persona-card b {display: block; font-size: 1.05rem; color: #17181F;}
.persona-card span {color: #6b7280; font-size: .9rem;}
.who {font-size: .85rem; color: #6b7280; margin-bottom: 2px;}
[data-testid="stChatMessage"] {animation: fadeUp .35s ease both;}
button[data-testid="stBaseButton-primary"] {background: #FF5A36; border-color: #FF5A36;}
button[data-testid="stBaseButton-primary"]:hover {background: #E84A28; border-color: #E84A28;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div class="hero-tag">AI 모의면접 에이전트</div>
  <div class="hero-title">불취업시장 탈출기</div>
  <div class="hero-sub">오늘도 서류는 통과했다. 이제 면접관 세 명이 기다린다.</div>
</div>
""", unsafe_allow_html=True)

SAMPLE_JOB = """[백엔드 개발자 (신입)]
주요 업무: 서비스 API 설계 및 개발, DB 설계 및 쿼리 최적화, 장애 대응 및 로그 분석
자격 요건: Python 또는 Java 중 하나 이상 가능, REST API 개발 경험, Git 협업 경험
우대 사항: AWS 등 클라우드 경험, Docker 사용 경험, 팀 프로젝트 리딩 경험"""

SAMPLE_RESUME = """컴퓨터소프트웨어학과 3학년으로, 팀 프로젝트에서 Python과 Flask로 학교 시설 예약 서비스를 개발했습니다.
팀장으로서 4명의 역할을 나누고 일정을 관리했습니다.
DB는 MySQL을 사용했고, 조회가 느려 인덱스를 추가해 개선한 경험이 있습니다.
Git으로 협업했으며, 배포 경험은 아직 부족하지만 Docker를 공부하고 있습니다.
문제를 끝까지 파고드는 성격으로, 열심히 하겠습니다."""

PERSONA_COLOR = {"1": "#E0A526", "2": "#5B7C99", "3": "#E2453C"}
AVATAR = {"1": ":material/sentiment_satisfied:", "2": ":material/psychology:",
          "3": ":material/local_fire_department:"}
USER_AVATAR = ":material/person:"
EVAL_AVATAR = ":material/fact_check:"

PERSONA_DESC = {
    "1": "공감부터 하고 부드럽게 물어봐요",
    "2": "숫자와 근거를 끝까지 캐물어요",
    "3": "말 끊고 허점을 바로 찔러요",
}

S = st.session_state
S.setdefault("stage", "setup")   # setup → interview → report
S.setdefault("chat", [])         # (role, text, avatar, name)
S.setdefault("history", "")
S.setdefault("scores", [])
S.setdefault("topic_idx", 0)
S.setdefault("followup_count", 0)
S.setdefault("followup", False)
S.setdefault("current_q", "")
S.setdefault("mode", "1")
S.setdefault("pkey", "1")
S.setdefault("q_count", 0)
S.setdefault("qa", [])           # (질문, 답변, 평가결과)


def split_name(label):
    """'😇 천사 팀장' -> ('😇', '천사 팀장')"""
    icon, _, name = label.partition(" ")
    return icon, name


def set_persona(key):
    """현재 면접관을 key('1'~'3')로 설정한다. 이름에서 이모지는 뺀다."""
    S.pkey = key
    S.name = split_name(PERSONAS[key][0])[1]
    S.persona = PERSONAS[key][1]


def safe_call(fn, *args):
    """API가 잠깐 죽어도 앱이 멈추지 않게 오류를 화면에 안내한다."""
    try:
        return fn(*args)
    except Exception as e:
        st.error("AI 응답을 받지 못했어요. 잠시 후 다시 시도해 주세요.")
        with st.expander("오류 내용"):
            st.code(str(e)[:500])
        st.stop()


def eval_line(r):
    star = " ".join(f"{k} {'●' if r['star'].get(k) else '○'}" for k in "STAR")
    return (f"구체성 {r['specificity']} · 직무연관성 {r['relevance']} · 논리성 {r['logic']}"
            f"　|　STAR {star}　|　{r['reason']}")


def load_sample():
    S.job_text = SAMPLE_JOB
    S.resume_text = SAMPLE_RESUME


# ---------- 1. 설정 화면 ----------
if S.stage == "setup":
    st.button("샘플 공고·자소서 불러오기", on_click=load_sample)
    job = st.text_area("채용공고", height=160, key="job_text",
                       placeholder="지원할 공고를 붙여넣으세요")
    resume = st.text_area("자소서", height=160, key="resume_text",
                          placeholder="내 자소서를 붙여넣으세요")

    st.markdown("##### 면접관을 고르세요")
    cols = st.columns(3)
    for col, (k, (label, _)) in zip(cols, PERSONAS.items()):
        name = split_name(label)[1]
        col.markdown(
            f'<div class="persona-card"><div class="dot" style="background:{PERSONA_COLOR[k]}">{name[0]}</div>'
            f'<b>{name}</b><span>{PERSONA_DESC[k]}</span></div>', unsafe_allow_html=True)

    labels = {split_name(v[0])[1]: k for k, v in PERSONAS.items()}
    labels["패널 모드 (3인 면접관)"] = "panel"
    pick = st.radio("면접관", list(labels.keys()), horizontal=True, label_visibility="collapsed")
    if labels[pick] == "panel":
        st.caption("새 질문마다 면접관이 바뀌고, 끝나면 세 사람이 합격 회의를 해요.")

    if st.button("면접 시작", type="primary", use_container_width=True):
        if not job.strip() or not resume.strip():
            st.warning("공고와 자소서를 모두 입력해 주세요.")
        else:
            with st.spinner("공고와 자소서 분석 중..."):
                S.analysis = safe_call(analyze, job, resume)
            S.mode = labels[pick]
            S.q_count = 0
            set_persona("1" if S.mode == "panel" else S.mode)
            S.topics = S.analysis["question_topics"][:3]
            with st.spinner("면접관이 들어오는 중..."):
                S.current_q = safe_call(make_question, S.persona, S.topics[0], "", False)
            S.chat.append(("assistant", S.current_q, AVATAR[S.pkey], S.name))
            S.stage = "interview"
            st.rerun()

# ---------- 2. 면접 화면 ----------
elif S.stage == "interview":
    total = len(S.topics)
    cur = min(S.topic_idx + 1, total)
    head = "패널 면접" if S.mode == "panel" else S.name
    st.subheader(head)
    st.progress(S.topic_idx / total, text=f"질문 {cur} / {total}")

    for role, text, icon, name in S.chat:
        if role == "assistant":
            with st.chat_message("assistant", avatar=icon):
                st.markdown(f'<div class="who">{name}</div>', unsafe_allow_html=True)
                st.write(text)
        elif role == "eval":
            with st.container(border=True):
                if text.get("intent"):
                    st.caption(f"평가자 Agent · 출제 의도: {text['intent']}")
                st.caption(eval_line(text))
        else:
            with st.chat_message("user", avatar=USER_AVATAR):
                st.write(text)

    answer = st.chat_input("답변을 입력하세요")
    if answer:
        with st.spinner("면접관이 메모하는 중..."):
            result = safe_call(evaluate, S.current_q, answer)
        S.chat.append(("user", answer, USER_AVATAR, "나"))
        S.chat.append(("eval", result, EVAL_AVATAR, "평가자"))
        S.qa.append((S.current_q, answer, result))
        S.history += f"면접관: {S.current_q}\n지원자: {answer}\n"
        S.scores.append(result)

        if result["verdict"] == "followup" and S.followup_count < 2:
            S.followup, S.followup_count = True, S.followup_count + 1
        else:
            S.followup, S.followup_count = False, 0
            S.topic_idx += 1

        if S.topic_idx >= total:
            S.stage = "report"
        else:
            # 패널 모드: 새 주제일 때만 면접관 교체 (꼬리질문은 같은 면접관이 이어감)
            if S.mode == "panel" and not S.followup:
                S.q_count += 1
                set_persona(["1", "2", "3"][S.q_count % 3])
            with st.spinner("면접관이 생각 중..."):
                S.current_q = safe_call(
                    make_question, S.persona, S.topics[S.topic_idx], S.history, S.followup)
            S.chat.append(("assistant", S.current_q, AVATAR[S.pkey], S.name))
        st.rerun()

# ---------- 3. 리포트 화면 ----------
elif S.stage == "report":
    st.subheader("면접 리포트")
    if "report" not in S:
        with st.spinner("리포트 쓰는 중..."):
            S.avg, S.report = safe_call(make_report, S.analysis, S.history, S.scores)

    cols = st.columns(3)
    for col, (label, value) in zip(cols, S.avg.items()):
        col.metric(label, f"{value:.1f} / 5")
        col.progress(min(value / 5, 1.0))

    st.markdown("##### STAR 구조 충족도")
    n = max(len(S.qa), 1)
    sc = st.columns(4)
    for col, (k, nm) in zip(sc, zip("STAR", ["상황", "과제", "행동", "결과"])):
        got = sum(1 for _, _, r in S.qa if r["star"].get(k))
        col.metric(f"{k} {nm}", f"{got} / {n}")

    st.write(S.report.replace("\n", "  \n"))

    st.divider()
    st.subheader("가장 약했던 답변, 이렇게 바꿔보세요")
    weakest = min(S.qa, key=lambda t: t[2]["specificity"] + t[2]["relevance"] + t[2]["logic"])
    if "rewrite" not in S:
        with st.spinner("답변 고쳐 쓰는 중..."):
            S.rewrite = safe_call(rewrite_answer, S.analysis, weakest[0], weakest[1], weakest[2]["reason"])
    st.caption(f"질문: {weakest[0]}")
    b, a = st.columns(2)
    with b:
        st.markdown("**Before**")
        st.info(weakest[1])
    with a:
        st.markdown("**After**")
        st.success(S.rewrite)

    if S.mode == "panel":
        st.divider()
        st.subheader("합격 회의")
        if "meeting" not in S:
            with st.spinner("면접관들이 회의 중..."):
                S.meeting = safe_call(panel_meeting, S.analysis, S.history, S.avg)
        for line in [l for l in S.meeting.split("\n") if l.strip()]:
            who, sep, body = line.partition(":")
            if not sep:
                st.write(line)
            elif who.strip().startswith("최종"):
                st.success(f"{who.strip()}: {body.strip()}")
            else:
                st.markdown(f"**{who.strip()}**　{body.strip()}")

    st.divider()
    if st.button("다시 하기", use_container_width=True):
        st.session_state.clear()
        st.rerun()