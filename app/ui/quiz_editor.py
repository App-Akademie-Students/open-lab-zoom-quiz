import streamlit as st

from app.models.quiz import Quiz


def render_quiz_editor(quiz: Quiz) -> None:
    """Rendert editierbare Felder für jede Frage und schreibt Änderungen direkt in `quiz`.

    `quiz` ist dieselbe Instanz wie `st.session_state.quiz` - Mutationen hier
    sind daher unmittelbar die neue Quelle der Wahrheit für spätere Reruns.
    Widget-Keys hängen an `question.id` (nicht am Listenindex), damit sie nach
    dem Löschen einer Frage stabil bleiben. `matching`/`rank_order` mutieren ihre
    typspezifischen Felder direkt in den jeweiligen Render-Funktionen, da ihre
    Struktur (pairs bzw. items/correct_order) von answers/right_answers abweicht.
    """
    for index, question in enumerate(quiz.questions, start=1):
        qid = question.id

        with st.expander(f"Frage {index}: {question.name}", expanded=True):
            new_name = st.text_input(
                "Frage",
                value=question.name,
                key=f"question_{qid}_name",
            )

            if question.type == "single":
                new_answers, new_right_answers = _render_single_fields(question, qid)
            elif question.type == "multiple":
                new_answers, new_right_answers = _render_multiple_fields(question, qid)
            elif question.type == "matching":
                _render_matching_fields(question, qid)
            else:  # "rank_order"
                _render_rank_order_fields(question, qid)

            new_explanation = st.text_area(
                "Erklärung zur richtigen Antwort (optional)",
                value=question.explanation,
                key=f"question_{qid}_explanation",
                help="Nur zur Kontrolle im Editor - wird nicht an Zoom übertragen.",
            )

            delete_clicked = st.button("Frage löschen", key=f"question_{qid}_delete")

        if delete_clicked:
            quiz.questions = [q for q in quiz.questions if q.id != qid]
            st.rerun()

        question.name = new_name
        question.explanation = new_explanation
        if question.type in ("single", "multiple"):
            question.answers = new_answers
            question.right_answers = new_right_answers


def _render_single_fields(question, qid: str) -> tuple[list[str], list[str]]:
    new_answers = [
        st.text_input(
            f"Antwort {answer_index}",
            value=answer,
            key=f"question_{qid}_answer_{answer_index}",
        )
        for answer_index, answer in enumerate(question.answers, start=1)
    ]

    current_correct_index = 0
    if question.right_answers and question.right_answers[0] in question.answers:
        current_correct_index = question.answers.index(question.right_answers[0])
    current_correct_index = min(current_correct_index, len(new_answers) - 1)

    selected_index = st.radio(
        "Richtige Antwort",
        options=list(range(len(new_answers))),
        format_func=lambda i: new_answers[i] or f"Antwort {i + 1}",
        index=current_correct_index,
        key=f"question_{qid}_correct",
    )
    return new_answers, [new_answers[selected_index]]


def _render_multiple_fields(question, qid: str) -> tuple[list[str], list[str]]:
    new_answers = [
        st.text_input(
            f"Antwort {answer_index}",
            value=answer,
            key=f"question_{qid}_answer_{answer_index}",
        )
        for answer_index, answer in enumerate(question.answers, start=1)
    ]

    # Reihenfolge der Antworten ändert sich nicht, daher lassen sich die alten
    # "richtig"-Markierungen positionsweise auf die (evtl. neu getippten) Antworten übertragen.
    old_flags = [answer in question.right_answers for answer in question.answers]

    st.write("Richtige Antworten (Mehrfachauswahl möglich):")
    selected_flags = [
        st.checkbox(
            new_answers[answer_index] or f"Antwort {answer_index + 1}",
            value=old_flags[answer_index],
            key=f"question_{qid}_correct_{answer_index}",
        )
        for answer_index in range(len(new_answers))
    ]
    new_right_answers = [answer for answer, is_correct in zip(new_answers, selected_flags) if is_correct]
    return new_answers, new_right_answers


def _render_matching_fields(question, qid: str) -> None:
    """Zeigt jedes Zuordnungspaar editierbar an; Paare lassen sich einzeln entfernen.

    Keys hängen an `pair.id` (nicht am Listenindex), damit sie nach dem Entfernen
    eines Paares für die übrigen Paare stabil bleiben.
    """
    st.write("Zuordnungspaare:")
    for pair in question.pairs:
        pid = pair.id
        col_left, col_right, col_delete = st.columns([3, 3, 1])
        with col_left:
            new_left = st.text_input(
                "Linke Seite",
                value=pair.left,
                key=f"question_{qid}_pair_{pid}_left",
                label_visibility="collapsed",
            )
        with col_right:
            new_right = st.text_input(
                "Rechte Seite",
                value=pair.right,
                key=f"question_{qid}_pair_{pid}_right",
                label_visibility="collapsed",
            )
        with col_delete:
            delete_pair_clicked = st.button("Entfernen", key=f"question_{qid}_pair_{pid}_delete")

        if delete_pair_clicked:
            question.pairs = [p for p in question.pairs if p.id != pid]
            st.rerun()

        pair.left = new_left
        pair.right = new_right


def _render_rank_order_fields(question, qid: str) -> None:
    """Zeigt die Elemente in der aktuell korrekten Reihenfolge editierbar an.

    `items` und `correct_order` werden hier bewusst identisch gehalten - der Editor
    zeigt und bearbeitet direkt "die richtige Reihenfolge", ohne eine separate
    (z. B. gemischte) Anzeige-Reihenfolge zu modellieren.

    Ein Versionszähler pro Frage sorgt dafür, dass die Text-Widgets nach einem
    Tausch (Nach-oben/-unten) frische Keys bekommen: Streamlit ignoriert `value=`
    für bereits bekannte Keys, ein reiner Index-Key würde nach einem Tausch also
    weiterhin den alten (nicht vertauschten) Text anzeigen.
    """
    version_key = f"question_{qid}_order_version"
    version = st.session_state.get(version_key, 0)

    st.write("Reihenfolge (korrekte Reihenfolge):")
    items = question.items
    last_index = len(items) - 1

    for item_index, item in enumerate(items):
        col_text, col_up, col_down = st.columns([6, 1, 1])
        with col_text:
            new_item = st.text_input(
                f"Element {item_index + 1}",
                value=item,
                key=f"question_{qid}_item_{item_index}_v{version}",
                label_visibility="collapsed",
            )
        with col_up:
            move_up_clicked = st.button(
                "Nach oben", key=f"question_{qid}_item_{item_index}_up", disabled=item_index == 0
            )
        with col_down:
            move_down_clicked = st.button(
                "Nach unten", key=f"question_{qid}_item_{item_index}_down", disabled=item_index == last_index
            )

        items[item_index] = new_item

        if move_up_clicked:
            items[item_index - 1], items[item_index] = items[item_index], items[item_index - 1]
        elif move_down_clicked:
            items[item_index + 1], items[item_index] = items[item_index], items[item_index + 1]
        else:
            continue

        question.items = items
        question.correct_order = list(items)
        st.session_state[version_key] = version + 1
        st.rerun()

    question.items = items
    question.correct_order = list(items)
