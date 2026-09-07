# Open Lab Quiz Generator

Streamlit-Anwendung, die mit Hilfe eines AI-Providers (standardmäßig OpenAI)
Multiple-Choice-Quizfragen zu einem beliebigen Thema generiert, sie im Browser
editierbar macht und das fertige Quiz als Umfrage (Poll) in ein bestehendes
Zoom-Webinar überträgt.

## Ablauf

```text
Eingaben (Webinar-ID, Quizname, Thema, Level, Qualität, ...)
   ↓
Fragen generieren (AI-Provider)
   ↓
Fragen bearbeiten / kontrollieren (Streamlit-Editor)
   ↓
Quiz in Zoom erstellen (Poll im Webinar)
```

Wird erneut auf "Fragen generieren" geklickt, werden die neu erzeugten Fragen
an das bestehende Quiz angehängt statt es zu ersetzen; bereits gelöschte oder
bearbeitete Fragen bleiben erhalten, exakte bzw. nahezu identische Duplikate
werden automatisch aussortiert.

Über **Quiz exportieren** wird der aktuelle Bearbeitungsstand als JSON-Datei
heruntergeladen; **Quiz importieren** lädt eine solche Datei wieder vollständig
in die Anwendung (und ersetzt dabei ein bereits vorhandenes Quiz). Ungültige
Dateien werden mit einer verständlichen Fehlermeldung abgelehnt.

Es wird bewusst nur **JSON** unterstützt: Da die vier Fragetypen strukturell
stark unterschiedliche Felder haben (`answers`/`right_answers` vs. `pairs` vs.
`items`/`correct_order`), wäre ein verlustfreier CSV-Export nur mit
verschachtelten Spalten oder JSON-in-Zellen möglich - das würde mehr Komplexität
schaffen als lösen. JSON bildet das interne Quiz-Modell 1:1 ab.

## Features

- Quizfragen-Generierung per AI-Provider (OpenAI Chat Completions oder ein
  lokales, Ollama-kompatibles Modell)
- Drei Qualitätsstufen (**Schnell / Standard / Hoch**) mit Kandidaten-Auswahl
  und optionalem AI-Review-Schritt vor der finalen Auswahl
- Voll editierbare Fragenübersicht (Fragetext, Antworten, richtige Antwort,
  Erklärung zur richtigen Antwort, Frage löschen) vor dem Upload
- Die AI liefert pro Frage eine kurze Begründung der richtigen Lösung
  (`explanation`); sie dient nur der Kontrolle im Editor und wird nicht an
  Zoom übertragen
- Erneutes Generieren ergänzt statt ersetzt bestehende Fragen
- Import/Export des kompletten Quiz als JSON (Fragetext, Antworten, richtige
  Antwort, Erklärung, `answer_required`) - unabhängig vom Zoom-Upload
- Strenge Pydantic-Validierung als letzte technische Prüfung vor dem
  Zoom-Upload (keine leeren/doppelten Antworten, genau eine richtige Antwort,
  mindestens eine Frage, ...)
- Zoom-Anbindung über Server-to-Server OAuth (Account Credentials Grant)

## Voraussetzungen

- Python 3.11+
- Ein Zoom-Konto mit einer Server-to-Server-OAuth-App (Account ID, Client ID,
  Client Secret) und Zugriff auf ein bestehendes Webinar
- Ein OpenAI-API-Key (bei Nutzung des Standard-Providers `openai`)

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
```

## Konfiguration

Konfiguration erfolgt über eine `.env`-Datei im Projektverzeichnis. Als
Vorlage dient `.env.example`:

```bash
cp .env.example .env
```

| Variable              | Beschreibung                                                         | Default                  |
| ---------------------- | --------------------------------------------------------------------- | ------------------------- |
| `ZOOM_ACCOUNT_ID`      | Account-ID der Zoom Server-to-Server-OAuth-App                        | –                          |
| `ZOOM_CLIENT_ID`       | Client-ID der OAuth-App                                               | –                          |
| `ZOOM_CLIENT_SECRET`   | Client-Secret der OAuth-App                                           | –                          |
| `AI_PROVIDER`          | `openai` oder `local`                                                 | `openai`                  |
| `OPENAI_API_KEY`       | API-Key für OpenAI (nur bei `AI_PROVIDER=openai`)                     | –                          |
| `OPENAI_MODEL`         | Zu verwendendes OpenAI-Modell                                         | `gpt-4o-mini`              |
| `LOCAL_MODEL_URL`      | Basis-URL des lokalen Modells (nur bei `AI_PROVIDER=local`)           | `http://localhost:11434`  |
| `LOCAL_MODEL_NAME`     | Modellname des lokalen Modells                                        | `llama3`                  |

`.env` ist in `.gitignore` eingetragen und wird niemals committet.

## Starten

```bash
streamlit run app.py
```

Die App ist danach standardmäßig unter `http://localhost:8501` erreichbar.

## Tests

```bash
pytest
```

## Projektstruktur

```text
app.py                        Streamlit-UI und Ablaufsteuerung
app/
  models/quiz.py              Pydantic-Modelle (Quiz, QuizQuestion, QuizGenerationParams, ...)
  services/
    prompt_service.py         Prompt-Erzeugung (Kandidaten- und Review-Prompt)
    quiz_service.py           Orchestrierung: Generierung, Qualitätsstufen, Merge, Auswahl
    quiz_io.py                Import/Export des Quiz als JSON (inkl. Validierung)
  providers/
    base.py                   AIProvider-Interface + JSON-Parsing/-Validierung
    openai_provider.py        OpenAI-Anbindung
    local_provider.py         Anbindung an ein lokales (Ollama-kompatibles) Modell
  clients/zoom_client.py      Zoom REST API (OAuth-Token, Poll anlegen)
  ui/quiz_editor.py           Editierbare Fragenübersicht (Streamlit-Widgets)
tests/                        Unit-Tests (Modelle, Prompt-Service)
quizzes/                      Beispiel-Payload im Zoom-Poll-Format
```

Architektur-Trennung: `Streamlit UI → Quiz Service → Prompt Service → AI Provider`,
mit `Zoom Client` als separater, von der Fragen-Generierung unabhängiger Baustein.

## Qualitätsstufen

| Stufe      | Vorgehen                                                                                     |
| ---------- | ---------------------------------------------------------------------------------------------- |
| Schnell    | Ein AI-Aufruf, exakt die gewünschte Anzahl Fragen, keine Nachbearbeitung                       |
| Standard   | Mehr Kandidaten als benötigt erzeugen, ähnliche/überzählige Fragen automatisch entfernen        |
| Hoch       | Kandidaten erzeugen → zweiter AI-Aufruf prüft/überarbeitet/verwirft → beste Fragen auswählen    |

## Hinweise

- Der AI-Provider erzeugt ausschließlich die Fragen; der Quizname wird immer
  vom Benutzer vorgegeben und nie von der AI erfunden.
- Zoom-Zugangsdaten, Access Tokens und Client Secrets werden nirgends geloggt
  oder in Fehlermeldungen ausgegeben.
- Es wird ausschließlich das Anlegen einer Quiz-Umfrage in einem **bestehenden**
  Webinar unterstützt; das Erstellen neuer Webinare ist nicht implementiert.
