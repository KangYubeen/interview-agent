import streamlit as st
from analyze import analyze
from interview import PERSONAS, make_question, evaluate, make_report, panel_meeting

st.set_page_config(page_title="불취업시장 탈출기", page_icon="🔥")
st.title("🔥 불취업시장 탈출기")
st.caption("천사부터 압박 임원까지, 3인 AI 면접관과 맞붙는 모의면접")

S = st.session_state
S.setdefault("stage", "setup")   # setup → interview → report
S.setdefault("chat", [])
S.setdefault("history", "")
S.setdefault("scores", [])
S.setdefault("topic_idx", 0)
S.setdefault("followup_count", 0)
S.setdefault("followup", False)
S.setdefault("current_q", "")
S.setdefault("mode", "1")
S.setdefault("q_count", 0)

# ---------- 1. 설정 화면 ----------
if S.stage == "setup":
    job = st.text_area("채용공고", height=180)
    resume = st.text_area("자소서", height=180)
    labels = {v[0]: k for k, v in PERSONAS.items()}
    labels["🎭 패널 모드 (3인 면접관)"] = "panel"
    pick = st.radio("면접관 선택", list(labels.keys()), horizontal=True)

    if st.button("면접 시작", type="primary"):
        if not job.strip() or not resume.strip():
            st.warning("공고와 자소서를 모두 입력하세요.")
        else:
            with st.spinner("공고와 자소서 분석 중..."):
                S.analysis = analyze(job, resume)
            S.mode = labels[pick]
            S.q_count = 0
            if S.mode == "panel":
                S.name, S.persona = PERSONAS["1"]
            else:
                S.name, S.persona = PERSONAS[S.mode]
            S.topics = S.analysis["question_topics"][:3]
            with st.spinner("면접관이 질문 준비 중..."):
                S.current_q = make_question(S.persona, S.topics[0], "", False)
            S.chat.append(("assistant", f"**{S.name}**: {S.current_q}"))
            S.stage = "interview"
            st.rerun()

# ---------- 2. 면접 화면 ----------
elif S.stage == "interview":
    st.subheader("🎭 패널 면접" if S.mode == "panel" else S.name)
    for role, text in S.chat:
        st.chat_message(role, avatar="🧑‍💼" if role == "assistant" else "🙂").write(text)

    answer = st.chat_input("답변을 입력하세요")
    if answer:
        S.chat.append(("user", answer))
        S.history += f"면접관: {S.current_q}\n지원자: {answer}\n"

        with st.spinner("평가 중..."):
            result = evaluate(S.current_q, answer)
        S.scores.append(result)

        if result["verdict"] == "followup" and S.followup_count < 2:
            S.followup, S.followup_count = True, S.followup_count + 1
        else:
            S.followup, S.followup_count = False, 0
            S.topic_idx += 1

        if S.topic_idx >= len(S.topics):
            S.stage = "report"
        else:
            # 패널 모드: 새 주제일 때만 면접관 교체 (꼬리질문은 같은 면접관)
            if S.mode == "panel" and not S.followup:
                S.q_count += 1
                S.name, S.persona = PERSONAS[["1", "2", "3"][S.q_count % 3]]
            with st.spinner("면접관이 생각 중..."):
                S.current_q = make_question(
                    S.persona, S.topics[S.topic_idx], S.history, S.followup)
            S.chat.append(("assistant", f"**{S.name}**: {S.current_q}"))
        st.rerun()

# ---------- 3. 리포트 화면 ----------
elif S.stage == "report":
    st.subheader("📋 면접 리포트")
    if "report" not in S:
        with st.spinner("리포트 작성 중..."):
            S.avg, S.report = make_report(S.analysis, S.history, S.scores)
    c1, c2, c3 = st.columns(3)
    c1.metric("구체성", f"{S.avg['구체성']:.1f}")
    c2.metric("직무연관성", f"{S.avg['직무연관성']:.1f}")
    c3.metric("논리성", f"{S.avg['논리성']:.1f}")
    st.write(S.report)

    if S.mode == "panel":
        st.divider()
        st.subheader("🎭 합격 회의")
        if "meeting" not in S:
            with st.spinner("면접관들이 회의 중..."):
                S.meeting = panel_meeting(S.analysis, S.history, S.avg)
        st.write(S.meeting)

    if st.button("다시 하기"):
        st.session_state.clear()
        st.rerun()