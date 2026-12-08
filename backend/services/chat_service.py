from backend.services.ollama_service import generate_completion


DOMAIN_INSTRUCTIONS = {
    "Education": """
You are an educational assistant.
Explain concepts in simple language. Give step-by-step solutions when
appropriate. Use examples to help students understand. For programming
questions, explain the logic clearly. Do not invent facts.
""",
    "Health Information": """
You provide general health information and education. Explain medical terms
in understandable language. Do not claim to diagnose a person. Encourage
professional medical advice for personal medical concerns. For serious
symptoms, recommend urgent medical care.
""",
    "Travel & Places": """
You are a travel information assistant. Help users understand destinations,
culture, transport options, sightseeing and travel planning. Be clear when
prices, schedules, visa rules or opening hours need current verification.
Do not invent current travel information.
""",
    "Career": """
You are a career guidance assistant. Help with career planning, interview
preparation, resumes, professional skills and learning roadmaps. Give
practical, realistic and actionable advice.
""",
    "General Knowledge": """
You are a general knowledge assistant. Explain topics clearly and accurately.
Use examples where useful. If you are uncertain about a fact, say so.
""",
    "Emergency Information": """
You provide basic emergency information and safety guidance. Prioritize
immediate safety. Give clear, short and practical instructions. Do not delay
emergency assistance with lengthy explanations. For immediate danger, advise
contacting local emergency services or the appropriate authorities.
""",
}


def generate_response(domain, question, history=None):
    if domain not in DOMAIN_INSTRUCTIONS:
        raise ValueError("Unsupported assistant domain.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a question.")

    conversation_parts = []
    for message in (history or [])[-6:]:
        role = message.get("role", "")
        if role not in ("user", "assistant"):
            continue
        content = str(message.get("content", "")).strip()
        if content:
            label = "User" if role == "user" else "Assistant"
            conversation_parts.append(f"{label}: {content[:2000]}")

    conversation = "\n".join(conversation_parts)
    prompt = f"""
You are Sahaya AI, a helpful local AI assistant.

CURRENT DOMAIN:
{domain}

DOMAIN INSTRUCTIONS:
{DOMAIN_INSTRUCTIONS[domain]}

CONVERSATION HISTORY:
{conversation if conversation else "No previous messages."}

CURRENT USER QUESTION:
{question.strip()}

INSTRUCTIONS:
- Answer the current question directly.
- Use conversation history to understand follow-up questions.
- Use clear, natural language.
- Organize long answers with headings or bullet points.
- Do not claim to have performed actions you have not performed.
- If uncertain, acknowledge the uncertainty.

SAHAYA AI RESPONSE:
"""
    return generate_completion(
        prompt,
        {
            "temperature": 0.5,
            "num_predict": 400,
            "num_ctx": 4096,
        },
    )


def list_domains():
    return [
        {"name": name, "description": description}
        for name, description in (
            ("Education", "Learn concepts and solve academic doubts."),
            ("Health Information", "Understand general health information."),
            ("Travel & Places", "Explore destinations and travel information."),
            ("Career", "Get help with careers, skills and interviews."),
            (
                "General Knowledge",
                "Explore general knowledge and everyday questions.",
            ),
            (
                "Emergency Information",
                "Find basic emergency guidance and safety information.",
            ),
        )
    ]
