import hashlib
import uuid

import streamlit as st

from utils.backend_client import (
    BackendError,
    MAX_PDF_SIZE_MB,
    ask_document,
    chat,
    delete_document,
    get_health,
    summarize_document,
    upload_document,
)


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Sahaya AI",
    page_icon="assets/sahaya-mark.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.logo(
    "assets/sahaya-mark.svg",
    size="large",
)


# ============================================================
# DOMAIN CONFIGURATION
# ============================================================

DOMAINS = {
    "Education": {
        "icon": "school",
        "description": "Learn concepts and solve academic doubts.",
        "illustration": "assets/domain-education.svg",
        "illustration_alt": (
            "An open book, study notes, and a guiding star for learning."
        ),
        "welcome_title": "Make room for a new idea.",
        "welcome_copy": (
            "Break down a tricky topic, build a study plan, or practice "
            "with step-by-step explanations."
        ),
    },
    "Health Information": {
        "icon": "health_and_safety",
        "description": "Understand general health information.",
        "illustration": "assets/domain-health.svg",
        "illustration_alt": (
            "A heart with a medical pulse line and a stethoscope."
        ),
        "welcome_title": "Health information, made clearer.",
        "welcome_copy": (
            "Explore general health topics and prepare questions for a "
            "qualified health professional."
        ),
    },
    "Travel & Places": {
        "icon": "travel_explore",
        "description": "Explore destinations and travel information.",
        "illustration": "assets/domain-travel.svg",
        "illustration_alt": (
            "A map marker over a mountain landscape and winding travel route."
        ),
        "welcome_title": "Your next adventure starts here.",
        "welcome_copy": (
            "Plan a trip, shape an itinerary, or get ideas for exploring "
            "a new place."
        ),
    },
    "Career": {
        "icon": "work",
        "description": "Get help with careers, skills and interviews.",
        "illustration": "assets/domain-career.svg",
        "illustration_alt": (
            "A professional briefcase with a checklist and progress stars."
        ),
        "welcome_title": "Take your next step with confidence.",
        "welcome_copy": (
            "Prepare for interviews, strengthen your resume, and plan "
            "the skills you want to grow."
        ),
    },
    "General Knowledge": {
        "icon": "lightbulb",
        "description": "Explore general knowledge and everyday questions.",
        "illustration": "assets/domain-knowledge.svg",
        "illustration_alt": (
            "A glowing lightbulb over a globe, representing ideas and discovery."
        ),
        "welcome_title": "Follow your curiosity.",
        "welcome_copy": (
            "Explore an everyday question, compare ideas, or discover "
            "how something works."
        ),
    },
    "Emergency Information": {
        "icon": "emergency",
        "description": "Find basic emergency guidance and safety information.",
        "illustration": "assets/domain-emergency.svg",
        "illustration_alt": (
            "A safety shield, first-aid kit, and emergency alert symbol."
        ),
        "welcome_title": "Be prepared. Stay safe.",
        "welcome_copy": (
            "Find basic preparedness tips and practical safety information. "
            "For immediate danger, contact local emergency services."
        ),
    },
}


# ============================================================
# SESSION STATE
# ============================================================

if "domain" not in st.session_state:
    st.session_state.domain = "Education"

if "chat_histories" not in st.session_state:
    st.session_state.chat_histories = {
        domain: [] for domain in DOMAINS
    }

if "conversations" not in st.session_state:
    st.session_state.conversations = {}
    st.session_state.active_conversation_ids = {}

    for domain in DOMAINS:
        messages = st.session_state.chat_histories.get(domain, [])
        conversation_id = uuid.uuid4().hex
        st.session_state.conversations[domain] = [
            {
                "id": conversation_id,
                "title": (
                    next(
                        (
                            message["content"].strip()[:48]
                            for message in messages
                            if message.get("role") == "user"
                            and message.get("content", "").strip()
                        ),
                        "New chat",
                    )
                ),
                "messages": messages,
            }
        ]
        st.session_state.active_conversation_ids[domain] = (
            conversation_id
        )

for domain in DOMAINS:
    if domain not in st.session_state.conversations:
        conversation_id = uuid.uuid4().hex
        st.session_state.conversations[domain] = [
            {
                "id": conversation_id,
                "title": "New chat",
                "messages": [],
            }
        ]
        st.session_state.active_conversation_ids[domain] = (
            conversation_id
        )

    if domain not in st.session_state.active_conversation_ids:
        st.session_state.active_conversation_ids[domain] = (
            st.session_state.conversations[domain][-1]["id"]
        )


def get_active_conversation(domain):
    conversations = st.session_state.conversations[domain]
    active_id = st.session_state.active_conversation_ids[domain]
    return next(
        conversation
        for conversation in conversations
        if conversation["id"] == active_id
    )

if "pdf_name" not in st.session_state:
    st.session_state.pdf_name = None

if "pdf_document_id" not in st.session_state:
    st.session_state.pdf_document_id = None

if "pdf_page_count" not in st.session_state:
    st.session_state.pdf_page_count = 0

if "pdf_chat" not in st.session_state:
    st.session_state.pdf_chat = []

if "pdf_file_signature" not in st.session_state:
    st.session_state.pdf_file_signature = None

if "pdf_error_signature" not in st.session_state:
    st.session_state.pdf_error_signature = None

if "pdf_success_signature" not in st.session_state:
    st.session_state.pdf_success_signature = None

if "pdf_summary" not in st.session_state:
    st.session_state.pdf_summary = {}

if "pending_domain_question" not in st.session_state:
    st.session_state.pending_domain_question = None


@st.cache_data(ttl=30, show_spinner=False)
def get_backend_status():
    return get_health()


# ============================================================
# HEADER
# ============================================================

logo_col, title_col = st.columns([0.1, 0.9], vertical_alignment="center")
with logo_col:
    st.image(
        "assets/sahaya-mark.svg",
        width=64,
        alt="Sahaya AI logo",
    )
with title_col:
    st.title("Sahaya AI", anchor=False)
st.caption(
    "Learn, explore and make sense of your documents — with an assistant "
    "that runs on your own computer."
)
try:
    backend_status = get_backend_status()
    backend_available = True
    ollama_available = backend_status["ollama_available"]
    ollama_message = backend_status["ollama_message"]
except BackendError as error:
    backend_status = None
    backend_available = False
    ollama_available = False
    ollama_message = str(error)

if backend_available and ollama_available:
    st.badge(
        "Local AI ready",
        icon=":material/check_circle:",
        color="green",
    )
else:
    st.badge(
        "Backend offline" if not backend_available else "Local AI offline",
        icon=":material/cloud_off:",
        color="orange",
    )
    with st.popover("Setup help", icon=":material/help:"):
        if not backend_available:
            st.caption(
                "Start the backend in another terminal with "
                "`python -m uvicorn backend.main:app --host 127.0.0.1 "
                "--port 8000`."
            )
        else:
            st.write(ollama_message)
        st.caption(
            "Start Ollama, then run `ollama pull llama3.2:3b` in a terminal."
        )


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.markdown("#### Your AI space")
    st.caption("Private by design. Powered on this device.")

    if backend_available and ollama_available:
        st.badge(
            "Model connected",
            icon=":material/check_circle:",
            color="green",
            help=ollama_message,
        )
    else:
        st.badge(
            "Backend offline" if not backend_available else "Model offline",
            icon=":material/cloud_off:",
            color="orange",
            help=ollama_message,
        )

    st.markdown("#### :material/explore: Choose an assistant")

    domain_options = list(DOMAINS.keys())

    selected_domain = st.selectbox(
        "Select an assistant",
        options=domain_options,
        index=domain_options.index(
            st.session_state.domain
        ),
        format_func=lambda item: (
            item
        ),
        key="domain_selector",
    )

    if selected_domain != st.session_state.domain:
        st.session_state.domain = selected_domain
        st.rerun()

    current_domain = st.session_state.domain

    st.caption(
        DOMAINS[current_domain]["description"]
    )

    st.markdown("#### :material/forum: Current conversation")

    current_conversation = get_active_conversation(current_domain)
    current_history = current_conversation["messages"]

    st.write(
        f"Messages in this chat: **{len(current_history)}**"
    )

    if st.button(
        "New chat",
        icon=":material/add:",
        width="stretch",
        key="new_domain_chat",
    ):
        conversation_id = uuid.uuid4().hex
        st.session_state.conversations[current_domain].append(
            {
                "id": conversation_id,
                "title": "New chat",
                "messages": [],
            }
        )
        st.session_state.active_conversation_ids[current_domain] = (
            conversation_id
        )
        st.rerun()

    st.markdown("#### :material/history: Recent chats")

    for conversation in reversed(
        st.session_state.conversations[current_domain]
    ):
        is_active = (
            conversation["id"]
            == st.session_state.active_conversation_ids[current_domain]
        )
        title = conversation["title"]
        if len(title) > 48:
            title = title[:45].rstrip() + "..."

        if st.button(
            title,
            key=f"select_chat_{current_domain}_{conversation['id']}",
            type="primary" if is_active else "secondary",
            icon=":material/chat_bubble:",
            width="stretch",
            help=(
                f"{len(conversation['messages'])} messages"
                if conversation["messages"]
                else "Empty conversation"
            ),
        ):
            st.session_state.active_conversation_ids[current_domain] = (
                conversation["id"]
            )
            st.rerun()


# ============================================================
# MAIN TABS
# ============================================================

domain_tab, pdf_tab = st.tabs(
    [
        "Chat",
        "PDF workspace",
    ]
)


# ============================================================
# TAB 1: DOMAIN ASSISTANT
# ============================================================

with domain_tab:

    current_domain = st.session_state.domain

    st.markdown(
        f"### :material/{DOMAINS[current_domain]['icon']}: "
        f"{current_domain}"
    )

    st.caption(
        DOMAINS[current_domain]["description"]
    )

    current_conversation = get_active_conversation(current_domain)
    if current_conversation["messages"]:
        st.caption(
            f":material/chat_bubble: "
            f"{current_conversation['title']}"
        )
    else:
        st.caption(
            ":material/lock: Private session · Your messages are sent only "
            "to your local Ollama model."
        )

    messages = current_conversation["messages"]

    for message in messages:

        avatar = (
            "assets/sahaya-mark.svg"
            if message["role"] == "assistant"
            else ":material/person:"
        )
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])

    if not messages:
        hero_image_col, hero_text_col = st.columns(
            [1.1, 0.9],
            vertical_alignment="center",
            gap="large",
        )
        with hero_image_col:
            st.image(
                DOMAINS[current_domain]["illustration"],
                alt=DOMAINS[current_domain]["illustration_alt"],
                width="stretch",
            )
        with hero_text_col:
            st.markdown(
                f"#### {DOMAINS[current_domain]['welcome_title']}"
            )
            st.caption(DOMAINS[current_domain]["welcome_copy"])

        st.markdown("#### :material/auto_awesome: Try asking")
        starter_questions = {
            "Education": [
                "Explain a difficult topic in simple terms",
                "Help me build a study plan",
                "Show me a step-by-step example",
                "Quiz me on a topic I am learning",
            ],
            "Health Information": [
                "Explain a common health term",
                "What questions should I ask my doctor?",
                "How can I evaluate health information?",
                "How can I build a healthy daily habit?",
            ],
            "Travel & Places": [
                "Help me plan a weekend trip",
                "What should I pack for a new destination?",
                "Suggest ways to explore a place responsibly",
                "Help me make a simple travel itinerary",
            ],
            "Career": [
                "Help me prepare for an interview",
                "Improve my resume summary",
                "Create a learning roadmap for a new skill",
                "What skills should I highlight for a job?",
            ],
            "General Knowledge": [
                "Explain an interesting everyday concept",
                "Compare two ideas or technologies",
                "Help me understand a recent topic",
                "Explain how something works step by step",
            ],
            "Emergency Information": [
                "What belongs in a basic emergency kit?",
                "How can I prepare an emergency contact plan?",
                "How do I find local emergency services?",
                "How can my household prepare for emergencies?",
            ],
        }
        starter_titles = {
            "Education": [
                "Understand",
                "Make a study plan",
                "Learn by example",
                "Check your understanding",
            ],
            "Health Information": [
                "Learn",
                "Prepare",
                "Check reliable sources",
                "Build a healthy habit",
            ],
            "Travel & Places": [
                "Plan a trip",
                "Pack well",
                "Explore thoughtfully",
                "Plan an itinerary",
            ],
            "Career": [
                "Get interview-ready",
                "Polish your resume",
                "Build a skill",
                "Show your strengths",
            ],
            "General Knowledge": [
                "Explore an idea",
                "Compare concepts",
                "Learn something new",
                "See how it works",
            ],
            "Emergency Information": [
                "Prepare a kit",
                "Make a plan",
                "Find local help",
                "Prepare together",
            ],
        }
        prompt_columns = st.columns(2, gap="medium")
        for column, prompt, card_title in zip(
            prompt_columns,
            starter_questions[current_domain],
            starter_titles[current_domain],
        ):
            with column:
                with st.container(border=True):
                    st.markdown(
                        f":material/auto_awesome: **{card_title}**"
                    )
                    st.caption("Tap a prompt to begin:")
                    if st.button(
                        prompt,
                        key=f"starter_{current_domain}_{prompt}",
                        icon=":material/arrow_forward:",
                        width="stretch",
                        wrap=True,
                        help=prompt,
                        type="secondary",
                    ):
                        st.session_state.pending_domain_question = prompt
                        st.rerun()

    question = st.chat_input(
        f"Ask a question about {current_domain}...",
        key=f"domain_input_{current_domain}",
    )
    suggested_question = st.session_state.pending_domain_question
    st.session_state.pending_domain_question = None
    question = question or suggested_question

    if question and question.strip():

        question = question.strip()

        messages.append(
            {
                "role": "user",
                "content": question,
            }
        )
        conversation = get_active_conversation(current_domain)
        if conversation["title"] == "New chat":
            conversation["title"] = question[:48].strip()

        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(question)

        with st.chat_message(
            "assistant",
            avatar="assets/sahaya-mark.svg",
        ):

            answer_placeholder = st.empty()

            try:
                with st.spinner("Sahaya AI is thinking..."):
                    response = chat(
                        current_domain,
                        question,
                        history=messages[:-1],
                    )
                answer = response["answer"]
                answer_placeholder.markdown(answer)
            except BackendError as error:
                answer = None
                st.error("Sahaya could not answer this message.")
                st.caption(str(error))

        if answer is not None:
            messages.append(
                {
                    "role": "assistant",
                    "content": answer,
                }
            )

        st.rerun()


# ============================================================
# TAB 2: PDF ASSISTANT
# ============================================================

with pdf_tab:

    st.markdown("### :material/description: Your document workspace")

    st.caption(
        "Summarize a PDF, pull out key points, or ask questions grounded in "
        "the document."
    )

    with st.container(border=True):
        st.markdown("#### :material/upload_file: Add a PDF")
        st.caption(
            f"Text-based PDF · Up to {MAX_PDF_SIZE_MB} MB and 500 pages. "
            "Documents are processed on this device."
        )
        uploaded_pdf = st.file_uploader(
            "Choose a PDF document",
            type=["pdf"],
            max_upload_size=MAX_PDF_SIZE_MB,
            key="pdf_uploader",
        )

    if uploaded_pdf is not None:
        pdf_bytes = uploaded_pdf.getvalue()
        current_signature = hashlib.sha256(pdf_bytes).hexdigest()

        if current_signature != st.session_state.pdf_file_signature:
            previous_document_id = st.session_state.pdf_document_id
            if previous_document_id is not None:
                try:
                    delete_document(previous_document_id)
                except BackendError as error:
                    st.warning(
                        "Could not clear the previous temporary document."
                    )
                    st.caption(str(error))

            st.session_state.pdf_document_id = None
            st.session_state.pdf_page_count = 0
            st.session_state.pdf_chat = []
            st.session_state.pdf_name = uploaded_pdf.name
            st.session_state.pdf_file_signature = current_signature
            st.session_state.pdf_error_signature = None
            st.session_state.pdf_success_signature = None

            try:
                document = upload_document(uploaded_pdf.name, pdf_bytes)
                st.session_state.pdf_document_id = document["document_id"]
                st.session_state.pdf_page_count = document["page_count"]
                st.session_state.pdf_success_signature = current_signature
            except BackendError as error:
                st.session_state.pdf_error_signature = current_signature
                st.error("Could not process this PDF.")
                st.caption(f"{type(error).__name__}: {error}")

        if (
            st.session_state.pdf_success_signature == current_signature
            and st.session_state.pdf_document_id
        ):
            st.badge(
                f"{st.session_state.pdf_page_count} readable pages",
                icon=":material/check_circle:",
                color="green",
            )
            st.caption(f"Loaded: {st.session_state.pdf_name}")
        elif st.session_state.pdf_error_signature == current_signature:
            st.warning(
                "Try another text-readable PDF. Scanned PDFs may require OCR."
            )
    elif st.session_state.pdf_file_signature is not None:
        if st.session_state.pdf_document_id is not None:
            try:
                delete_document(st.session_state.pdf_document_id)
            except BackendError as error:
                st.warning("Could not clear the temporary PDF from the backend.")
                st.caption(str(error))
        st.session_state.pdf_document_id = None
        st.session_state.pdf_page_count = 0
        st.session_state.pdf_chat = []
        st.session_state.pdf_name = None
        st.session_state.pdf_file_signature = None
        st.session_state.pdf_error_signature = None
        st.session_state.pdf_success_signature = None

    if not st.session_state.pdf_document_id:
        hero_image_col, hero_text_col = st.columns(
            [1.1, 0.9],
            vertical_alignment="center",
            gap="large",
        )
        with hero_image_col:
            st.image(
                "assets/pdf-welcome.svg",
                alt="Illustrated PDF document with highlighted notes and key points",
                width="stretch",
            )
        with hero_text_col:
            st.markdown("#### Your documents, made easier.")
            st.caption(
                "Turn a long PDF into a clear summary, find the important "
                "details, and ask questions with page references."
            )

        with st.container(border=True):
            st.markdown("#### :material/auto_stories: What you can do")
            guide_cols = st.columns(3)
            for column, icon, title, description in zip(
                guide_cols,
                ("summarize", "format_list_bulleted", "manage_search"),
                ("Get the gist", "Find key ideas", "Ask with sources"),
                (
                    "Create a readable summary of your document.",
                    "Extract important facts, dates and concepts.",
                    "Ask questions and see which pages support the answer.",
                ),
            ):
                with column:
                    st.markdown(f":material/{icon}: **{title}**")
                    st.caption(description)

    else:

        current_signature = st.session_state.pdf_file_signature
        document_id = st.session_state.pdf_document_id

        # ----------------------------------------------------
        # PDF SUMMARY AND KEY POINTS
        # ----------------------------------------------------

        st.markdown("#### :material/auto_awesome: Understand your document")

        summary_col, points_col = st.columns(2, gap="medium")

        summary_key = (
            current_signature,
            "summary",
        )

        points_key = (
            current_signature,
            "key_points",
        )

        with summary_col:

            with st.container(border=True):
                st.markdown(":material/summarize: **Document summary**")
                st.caption("A concise overview of the main ideas.")
                if st.button(
                    "Generate summary",
                    icon=":material/auto_awesome:",
                    width="stretch",
                    key="generate_pdf_summary",
                ):
                    try:
                        with st.spinner("Generating document summary..."):
                            response = summarize_document(
                                document_id,
                                summary_type="summary",
                            )
                        st.session_state.pdf_summary[summary_key] = (
                            response["summary"]
                        )
                    except BackendError as error:
                        st.error("Could not generate the document summary.")
                        st.caption(str(error))

        with points_col:

            with st.container(border=True):
                st.markdown(":material/checklist: **Key points**")
                st.caption("Surface the most useful facts and takeaways.")
                if st.button(
                    "Extract key points",
                    icon=":material/push_pin:",
                    width="stretch",
                    key="generate_pdf_key_points",
                ):
                    try:
                        with st.spinner("Extracting key points..."):
                            response = summarize_document(
                                document_id,
                                summary_type="key_points",
                            )
                        st.session_state.pdf_summary[points_key] = (
                            response["summary"]
                        )
                    except BackendError as error:
                        st.error("Could not extract key points.")
                        st.caption(str(error))

        if summary_key in st.session_state.pdf_summary:

            summary_text = (
                st.session_state.pdf_summary[summary_key]
            )

            with st.container(border=True):
                st.markdown("#### :material/menu_book: Document summary")
                st.markdown(summary_text)
                st.download_button(
                    "Download summary",
                    data=summary_text,
                    file_name="sahaya_ai_summary.txt",
                    mime="text/plain",
                    key="download_pdf_summary",
                    icon=":material/download:",
                )

        if points_key in st.session_state.pdf_summary:

            points_text = (
                st.session_state.pdf_summary[points_key]
            )

            with st.container(border=True):
                st.markdown("#### :material/checklist: Important key points")
                st.markdown(points_text)
                st.download_button(
                    "Download key points",
                    data=points_text,
                    file_name="sahaya_ai_key_points.txt",
                    mime="text/plain",
                    key="download_pdf_key_points",
                    icon=":material/download:",
                )

        st.divider()

        # ----------------------------------------------------
        # PDF CONVERSATION HISTORY
        # ----------------------------------------------------

        st.markdown("#### :material/forum: Ask your document")

        pdf_messages = st.session_state.pdf_chat

        for message in pdf_messages:

            avatar = (
                "assets/sahaya-mark.svg"
                if message["role"] == "assistant"
                else ":material/person:"
            )
            with st.chat_message(message["role"], avatar=avatar):

                st.markdown(message["content"])

                source_pages = message.get(
                    "source_pages",
                    [],
                )
                sources = message.get("sources", [])

                if (
                    message["role"] == "assistant"
                    and source_pages
                ):

                    st.caption(
                        ":material/menu_book: Source pages: "
                        + ", ".join(
                            str(number)
                            for number in source_pages
                        )
                    )

                    with st.expander(
                        "View retrieved PDF sources",
                        icon=":material/visibility:",
                    ):

                        for page_data in sources:
                            st.markdown(
                                f"#### :material/description: PDF page "
                                f"{page_data['page']}"
                            )
                            st.text(page_data["text"])

        st.caption(
            ":material/verified_user: Answers are based on the document "
            "excerpts shown with each response."
        )
        pdf_question = st.chat_input(
            "Ask a question about your document...",
            key="pdf_chat_input",
        )

        if pdf_question and pdf_question.strip():

            pdf_question = pdf_question.strip()

            pdf_messages.append(
                {
                    "role": "user",
                    "content": pdf_question,
                }
            )

            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(pdf_question)

            with st.chat_message(
                "assistant",
                avatar="assets/sahaya-mark.svg",
            ):

                answer_placeholder = st.empty()

                try:
                    with st.spinner(
                        "Searching your PDF and preparing an answer..."
                    ):
                        response = ask_document(
                            document_id,
                            pdf_question,
                            history=pdf_messages[:-1],
                        )
                    answer = response["answer"]
                    source_pages = response["source_pages"]
                    sources = response["sources"]
                    answer_placeholder.markdown(answer)

                    if source_pages:
                        st.caption(
                            ":material/menu_book: Source pages: "
                            + ", ".join(
                                str(number) for number in source_pages
                            )
                        )
                        with st.expander(
                            "View retrieved PDF sources",
                            icon=":material/visibility:",
                        ):
                            for page_data in sources:
                                st.markdown(
                                    f"#### :material/description: PDF page "
                                    f"{page_data['page']}"
                                )
                                st.text(page_data["text"])

                    pdf_messages.append(
                        {
                            "role": "assistant",
                            "content": answer,
                            "source_pages": source_pages,
                            "sources": sources,
                        }
                    )
                except BackendError as error:
                    st.error("Could not answer this document question.")
                    st.caption(str(error))

            st.rerun()

        st.divider()

        if st.button(
            "Clear document chat",
            icon=":material/delete_sweep:",
            key="clear_pdf_chat_main",
        ):

            st.session_state.pdf_chat = []
            st.rerun()


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.markdown(
    """
    **Sahaya AI** · Powered by your local Ollama model  
    AI-generated information can be incorrect. Verify important information
    with reliable sources. For medical emergencies or immediate danger,
    contact the appropriate emergency services.
    """,
)