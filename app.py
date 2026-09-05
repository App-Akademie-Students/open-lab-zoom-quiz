import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError

from app.clients.zoom_client import ZoomClient
from app.models.quiz import Quiz, QuizGenerationParams, validate_webinar_id
from app.providers import get_ai_provider
from app.services.quiz_service import generate_quiz, merge_quiz
from app.ui.quiz_editor import render_quiz_editor

load_dotenv()

st.set_page_config(page_title="Open Lab Quiz Generator", page_icon="📝")
st.title("Open Lab Quiz Generator")

if "quiz" not in st.session_state:
    st.session_state.quiz = None

webinar_id = st.text_input(
    "Webinar-ID",
    key="webinar_id",
    placeholder="123456789",
)
st.caption("Kann jederzeit geändert werden - auch nach dem Generieren/Bearbeiten der Fragen.")

with st.form("quiz_form"):
    quiz_name = st.text_input(
        "Quizname",
        placeholder="Open Lab Spotlight – Programmiersprachen",
    )
    num_questions = st.number_input(
        "Anzahl der Fragen", min_value=1, max_value=20, value=5, step=1
    )
    topic = st.text_area(
        "Beschreibung des Quizthemas", placeholder="Zukunft von Programmiersprachen"
    )
    level = st.selectbox(
        "Schwierigkeitsgrad / Level", ["Anfänger", "Fortgeschritten", "Experte"]
    )
    question_type = st.selectbox("Fragentyp", ["single", "multiple", "matching", "rank_order"])
    num_answers = st.number_input(
        "Anzahl der möglichen Antworten pro Frage", min_value=2, max_value=6, value=4, step=1
    )
    quality = st.selectbox("Qualität", ["Schnell", "Standard", "Hoch"], index=1)
    generate_clicked = st.form_submit_button("Fragen generieren")

if generate_clicked:
    try:
        params = QuizGenerationParams(
            webinar_id=webinar_id,
            quiz_name=quiz_name,
            num_questions=int(num_questions),
            topic=topic,
            level=level,
            question_type=question_type,
            num_answers=int(num_answers),
            quality=quality,
        )
    except ValidationError as exc:
        st.error(f"Eingaben ungültig:\n\n{exc}")
    else:
        with st.spinner("Quizfragen werden generiert..."):
            try:
                provider = get_ai_provider()
                generated_quiz = generate_quiz(params, provider)
            except Exception as exc:  # noqa: BLE001 - Fehler dem User anzeigen
                st.error(f"Fehler bei der Quiz-Generierung: {exc}")
            else:
                if st.session_state.quiz is None:
                    st.session_state.quiz = generated_quiz
                else:
                    st.session_state.quiz = merge_quiz(st.session_state.quiz, generated_quiz)

if st.session_state.quiz is not None:
    quiz = st.session_state.quiz

    st.success(f"{len(quiz.questions)} Fragen insgesamt vorhanden.")
    st.subheader(quiz.title)
    st.caption("Bitte Fragen und Antworten bearbeiten und kontrollieren, bevor sie an Zoom übertragen werden.")

    render_quiz_editor(quiz)

    if st.button("Quiz in Zoom erstellen"):
        try:
            validated_quiz = Quiz.model_validate(quiz.model_dump())
        except ValidationError as exc:
            st.error(f"Das Quiz enthält ungültige Angaben und kann nicht hochgeladen werden:\n\n{exc}")
        else:
            try:
                target_webinar_id = validate_webinar_id(st.session_state.get("webinar_id", ""))
            except ValueError as exc:
                st.error(f"Webinar-ID ungültig: {exc}")
            else:
                with st.spinner("Quiz wird in Zoom erstellt..."):
                    try:
                        zoom_client = ZoomClient()
                        access_token = zoom_client.get_access_token()
                        result = zoom_client.create_poll(
                            access_token, target_webinar_id, validated_quiz
                        )
                    except Exception as exc:  # noqa: BLE001 - Fehler dem User anzeigen
                        st.error(f"Fehler beim Erstellen des Quiz in Zoom: {exc}")
                    else:
                        poll_id = result.get("id", "unbekannt")
                        st.success(f"Quiz wurde in Zoom erstellt (Poll-ID: {poll_id}).")
