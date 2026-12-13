import json
from llm import ask_llm

def analyze(job_text, resume_text):
    system = "너는 채용 전문가야. 반드시 JSON만 출력하고, 설명이나 코드블록 표시는 쓰지 마."
    user = f"""아래 채용공고와 자소서를 비교 분석해.

형식:
{{
  "required_skills": ["공고가 요구하는 역량"],
  "strengths": ["자소서에서 공고와 잘 맞는 점"],
  "weaknesses": ["공고 대비 부족하거나 근거가 빈약한 점"],
  "question_topics": ["면접에서 파고들 주제 5개"]
}}

[채용공고]
{job_text}

[자소서]
{resume_text}"""

    for _ in range(3):
        text = ask_llm(system, user, max_tokens=2000)
        text = text.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            continue
    raise ValueError("분석 결과를 JSON으로 받지 못했습니다.")

if __name__ == "__main__":
    job = open("sample_job.txt", encoding="utf-8").read()
    resume = open("sample_resume.txt", encoding="utf-8").read()
    print(json.dumps(analyze(job, resume), ensure_ascii=False, indent=2))