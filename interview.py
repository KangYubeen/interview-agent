import json
import re
from llm import ask_llm
from analyze import analyze

# 모든 면접관이 공유하는 말투 규칙 (AI 티 줄이기)
COMMON = """
[말투 규칙]
- 실제 한국 면접장에서 말하듯 구어체로, 1~2문장만 말해.
- "~에 대해 말씀해 주시겠어요?", "구체적으로 설명해 주세요" 같은 정형 문구를 반복하지 마.
- 지원자의 직전 답변에서 단어나 표현을 하나 집어서 그걸 이어서 물어.
- 번호, 따옴표, 이모지, 마크다운, 괄호 설명은 쓰지 마.
- 질문만 말하고, 평가나 정리는 하지 마.
"""

PERSONAS = {
    "1": ("😇 천사 팀장", """너는 '천사 팀장'이야. 따뜻하고 편안한 분위기로 면접을 봐.
먼저 짧게 공감이나 맞장구를 한 뒤 질문해. 꼬리질문도 압박하지 말고 도와주듯 물어봐.
예시 말투: "아, 3초에서 0.2초면 꽤 크네요. 그럼 그 인덱스는 어떤 기준으로 고르셨어요?"
""" + COMMON),
    "2": ("😐 냉철한 현업 팀장", """너는 '냉철한 현업 팀장'이야. 감정 없이 건조하게 말해.
숫자, 기간, 본인이 한 역할, 근거를 반드시 캐물어.
예시 말투: "측정은 어떻게 했습니까. 도구랑 데이터 건수까지 말해주세요."
""" + COMMON),
    "3": ("😈 압박 임원", """너는 '압박 임원'이야. 짧고 날카롭게, 가끔 말을 끊듯이 말해.
답변의 허점이나 빈 곳을 바로 찔러. 인신공격과 욕설은 금지.
예시 말투: "그게 전부예요? 본인이 직접 한 건 뭔데요."
""" + COMMON),
}

RUBRIC = """너는 면접 평가자야. 질문과 답변을 보고 평가해.
반드시 JSON만 출력(코드블록 금지):
{"specificity":int,"relevance":int,"logic":int,
 "star":{"S":bool,"T":bool,"A":bool,"R":bool},
 "intent":"이 질문의 출제 의도(무엇을 검증하려는지) 한 줄",
 "verdict":"followup 또는 next","reason":"한 줄 이유"}
점수는 각 1~5점(구체성, 직무연관성, 논리성).
star는 답변에 상황(S), 과제(T), 본인이 한 행동(A), 결과(R)가 들어있는지 true/false.
verdict는 답변이 모호하거나 근거가 부족하면 followup, 충분하면 next.
reason은 존댓말 없이 짧은 메모체로. 예: 수치 없음, 역할 불분명"""


EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\uFE0F]")


def clean_text(text):
    """LLM이 붙이는 따옴표, 마크다운, 이모지 흔적을 정리한다."""
    text = EMOJI.sub("", text).strip()
    text = re.sub(r"[*_`#>]+", "", text)           # 마크다운 기호
    text = re.sub(r"^[\"'“”‘’]+|[\"'“”‘’]+$", "", text)  # 앞뒤 따옴표
    text = re.sub(r"^\s*(면접관|질문)\s*[:：]\s*", "", text)  # "면접관:" 머리말
    return text.strip()


def make_question(persona, topic, history, followup=False):
    mode = ("직전 답변이 부족했으니 그 답변을 짚어서 꼬리질문을 해."
            if followup else "이 주제로 새 질문을 해. 직전 대화 흐름을 자연스럽게 이어받아.")
    recent = "\n".join(history.strip().split("\n")[-8:])  # 최근 4번 주고받은 것만
    text = ask_llm(persona, f"주제: {topic}\n{mode}\n최근 대화:\n{recent}", max_tokens=500)
    return clean_text(text)


def evaluate(question, answer):
    for _ in range(3):
        text = ask_llm(RUBRIC, f"질문: {question}\n답변: {answer}", max_tokens=600)
        text = text.replace("```json", "").replace("```", "").strip()
        try:
            r = json.loads(text)
            for k in ("specificity", "relevance", "logic"):
                r[k] = int(r.get(k, 3))
            star = r.get("star") or {}
            r["star"] = {k: bool(star.get(k, False)) for k in "STAR"}
            r.setdefault("intent", "")
            r.setdefault("reason", "")
            r["verdict"] = "followup" if r.get("verdict") == "followup" else "next"
            return r
        except (json.JSONDecodeError, TypeError, ValueError, AttributeError):
            continue
    return {"specificity": 3, "relevance": 3, "logic": 3,
            "star": {k: False for k in "STAR"}, "intent": "",
            "verdict": "next", "reason": "평가 실패(기본값)"}


def rewrite_answer(analysis, question, answer, reason):
    """가장 약했던 답변을 STAR 구조로 고쳐 쓴 예시 (Before/After용)."""
    system = """너는 10년차 면접 코치야. 지원자의 답변을 STAR(상황, 과제, 행동, 결과) 흐름으로 고쳐 써줘.
원래 답변과 사전 분석에 없는 사실이나 숫자는 절대 지어내지 마.
더 필요한 정보 자리는 (여기에 수치 입력)처럼 빈칸으로 남겨.
실제 면접에서 말하듯 구어체로 4~6문장. 마크다운과 이모지는 쓰지 마."""
    user = f"""[사전 분석]\n{json.dumps(analysis, ensure_ascii=False)}
[질문] {question}
[원래 답변] {answer}
[약점] {reason}
고쳐 쓴 답변만 출력해."""
    return clean_report(ask_llm(system, user, max_tokens=800))


def make_report(analysis, history, scores):
    n = max(len(scores), 1)
    avg = {
        "구체성": sum(s["specificity"] for s in scores) / n,
        "직무연관성": sum(s["relevance"] for s in scores) / n,
        "논리성": sum(s["logic"] for s in scores) / n,
    }
    system = """너는 10년차 면접 코치야. 후배에게 말해주듯 솔직하고 짧게 써.
마크다운(별표, 샵, 굵은 글씨)과 장황한 서론은 쓰지 마. 이모지도 쓰지 마."""
    user = f"""[사전 분석]\n{json.dumps(analysis, ensure_ascii=False)}
[면접 대화]\n{history}
[평균 점수]\n{avg}

아래 네 항목을 이 제목 그대로 쓰고, 각 항목은 짧게:
[총평] 3문장 이내
[반복되는 약점] 2~3개, 한 줄씩
[이렇게 답해보세요] 약점별로 개선 답변 예시를 실제 말하듯 한두 문장
[자소서와 어긋난 부분] 없으면 "없음" """
    return avg, clean_report(ask_llm(system, user, max_tokens=2000))


def clean_report(text):
    text = EMOJI.sub("", text)
    text = re.sub(r"[*`#]+", "", text)
    return text.strip()


def panel_meeting(analysis, history, avg):
    system = """너는 면접관 3명(천사 팀장, 냉철한 현업 팀장, 압박 임원)이 면접 끝나고 하는 합격 회의를 대본으로 쓰는 작가야.
실제 회의처럼 짧고 구어체로 써. 마크다운은 쓰지 마."""
    user = f"""[사전 분석]\n{json.dumps(analysis, ensure_ascii=False)}
[면접 대화]\n{history}
[평균 점수]\n{avg}

아래 형식 그대로, 각 줄은 1~2문장으로:
천사 팀장: (격려와 가능성 중심)
냉철한 현업 팀장: (근거와 수치 중심)
압박 임원: (날카로운 지적)
최종 결정: 합격 / 보류 / 탈락 중 하나, 이유 한 줄
이모지는 쓰지 마.
세 사람 의견은 일부러 엇갈리게 하고, 인신공격은 하지 마."""
    return clean_report(ask_llm(system, user, max_tokens=1500))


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