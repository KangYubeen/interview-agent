import json
from llm import ask_llm
from analyze import analyze

PERSONAS = {
    "1": ("😇 천사 팀장", """너는 '천사 팀장'이야. 공감 먼저 하고, 부드러운 말투로 질문해.
꼬리질문도 압박하지 말고 도와주듯 물어봐. 한 번에 질문 하나만, 2문장 이내로."""),
    "2": ("😐 냉철한 현업 팀장", """너는 '냉철한 현업 팀장'이야. 감정 표현 없이 건조하게 말해.
구체적 수치, 기간, 본인 역할, 근거를 반드시 캐물어. 한 번에 질문 하나만, 2문장 이내로."""),
    "3": ("😈 압박 임원", """너는 '압박 임원'이야. 짧고 날카롭게 말해.
"그게 전부입니까?", "그래서 본인이 한 건 뭡니까?" 같은 식으로 약점을 파고들어.
단, 인신공격이나 욕설은 금지. 한 번에 질문 하나만, 2문장 이내로."""),
}

RUBRIC = """평가 기준(각 1~5점): 구체성, 직무연관성, 논리성.
반드시 JSON만 출력: {"specificity":int,"relevance":int,"logic":int,"verdict":"followup 또는 next","reason":"한 줄 이유"}
verdict는 답변이 모호하거나 근거가 부족하면 followup, 충분하면 next."""

def make_question(persona, topic, history, followup=False):
    mode = "직전 답변이 부족했으니 꼬리질문을 해." if followup else "이 주제로 새 질문을 해."
    return ask_llm(persona, f"주제: {topic}\n{mode}\n지금까지 대화:\n{history}", max_tokens=500)

def evaluate(question, answer):
    for _ in range(3):
        text = ask_llm(RUBRIC, f"질문: {question}\n답변: {answer}", max_tokens=500)
        text = text.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            continue
    return {"specificity": 3, "relevance": 3, "logic": 3,
            "verdict": "next", "reason": "평가 실패(기본값)"}

def make_report(analysis, history, scores):
    n = len(scores)
    avg = {
        "구체성": sum(s["specificity"] for s in scores) / n,
        "직무연관성": sum(s["relevance"] for s in scores) / n,
        "논리성": sum(s["logic"] for s in scores) / n,
    }
    system = "너는 면접 코치야. 아래 면접 기록을 보고 리포트를 한국어로 써줘."
    user = f"""[사전 분석]\n{json.dumps(analysis, ensure_ascii=False)}
[면접 대화]\n{history}
[평균 점수]\n{avg}

아래 형식으로 작성:
1. 총평 (3문장)
2. 반복되는 약점 2~3개
3. 약점별 개선 답변 예시
4. 자소서와 답변이 어긋난 부분 (있다면)"""
    return avg, ask_llm(system, user, max_tokens=2000)

def panel_meeting(analysis, history, avg):
    system = "너는 면접관 3명(천사 팀장, 냉철한 현업 팀장, 압박 임원)의 합격 회의를 대본으로 써주는 작가야."
    user = f"""[사전 분석]\n{json.dumps(analysis, ensure_ascii=False)}
[면접 대화]\n{history}
[평균 점수]\n{avg}

아래 형식으로 작성:
😇 천사 팀장: (격려 중심 평가 2문장)
😐 냉철한 현업 팀장: (근거 중심 평가 2문장)
😈 압박 임원: (날카로운 평가 2문장)
⚖️ 최종 결정: 합격 / 보류 / 탈락 중 하나 + 한 줄 사유
세 사람의 의견이 일부러 엇갈리게 써줘. 인신공격은 금지."""
    return ask_llm(system, user, max_tokens=1500)

def main():
    job = open("sample_job.txt", encoding="utf-8").read()
    resume = open("sample_resume.txt", encoding="utf-8").read()
    analysis = analyze(job, resume)

    print("면접관을 고르세요: 1) 천사 팀장  2) 냉철한 현업 팀장  3) 압박 임원")
    choice = input("번호: ").strip()
    name, persona = PERSONAS.get(choice, PERSONAS["1"])

    topics = analysis["question_topics"][:3]
    history, scores = "", []

    for topic in topics:
        followup_count, followup = 0, False
        while True:
            q = make_question(persona, topic, history, followup)
            print(f"\n{name}: {q}")
            a = input("나: ")
            history += f"면접관: {q}\n지원자: {a}\n"

            result = evaluate(q, a)
            scores.append(result)
            print(f"   (평가: {result['reason']})")

            if result["verdict"] == "followup" and followup_count < 2:
                followup, followup_count = True, followup_count + 1
            else:
                break

    avg, report = make_report(analysis, history, scores)
    print("\n===== 면접 리포트 =====")
    print("평균 점수:", avg)
    print(report)

if __name__ == "__main__":
    main()