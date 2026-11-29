import csv
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
EVIDENCE_DIR = PROJECT_DIR / "evidence"
LOG_PATH = EVIDENCE_DIR / "usage_log.csv"
OLLAMA_URL = "http://localhost:11434/api/generate"

TASKS = {
    "Стислий конспект": "Створи структурований стислий конспект українською. Збережи ключові поняття, визначення, факти та зв'язки. Не додавай фактів, яких немає в матеріалі.",
    "Пояснення простою мовою": "Поясни матеріал простою українською, ніби студент уперше вивчає тему. Розбий пояснення на логічні частини та наведи зрозумілі приклади.",
    "Головне для запам'ятовування": "Виділи найважливіше для повторення: ключові поняття, короткі визначення, основні правила та зв'язки. Не створюй тестових питань.",
    "Пояснення програмного коду": "Поясни призначення коду українською: загальну логіку, важливі рядки, функції, змінні та можливі проблеми. Не вигадуй поведінку, якої код не має.",
    "Допомога з лабораторною роботою": "Допоможи розібрати умову лабораторної роботи: сформулюй мету, поясни вимоги, розбий виконання на етапи та вкажи, що потрібно перевірити. Не вигадуй вимог.",
}


def ask_ollama(model: str, prompt: str) -> str:
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL, data=payload,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result.get("response", "").strip()
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "Не вдалося підключитися до Ollama. Переконайтеся, що Ollama встановлена та запущена. "
            "Відкрийте Ollama або запустіть команду `ollama serve` у другому вікні CMD."
        ) from exc


st.set_page_config(page_title="AI-помічник студента", page_icon="📚", layout="wide")
st.title("📚 AI-помічник студента")
st.write("Допомагає працювати з лекціями, конспектами, кодом і лабораторними завданнями.")
st.info("Безкоштовний локальний режим: відповіді генерує модель на вашому комп'ютері через Ollama. API-ключ не потрібен.")

with st.sidebar:
    st.header("Налаштування")
    model = st.text_input("Назва моделі Ollama", value="llama3.2:3b")
    st.caption("Модель має бути завантажена в Ollama. Наприклад: llama3.2:3b")

task = st.selectbox("Що потрібно зробити?", list(TASKS.keys()))
uploaded = st.file_uploader("Завантажити матеріал (.txt або .md)", type=["txt", "md"])
default_text = uploaded.getvalue().decode("utf-8", errors="replace") if uploaded else ""
material = st.text_area(
    "Навчальний матеріал, код або умова завдання", value=default_text, height=300,
    placeholder="Вставте текст лекції, конспект, код або умову лабораторної роботи..."
)
extra = st.text_input("Додаткове уточнення (необов'язково)", placeholder="Наприклад: поясни на простому прикладі")

if st.button("Опрацювати матеріал", type="primary", use_container_width=True):
    if not material.strip():
        st.warning("Спочатку вставте текст або завантажте файл.")
    elif not model.strip():
        st.warning("Вкажіть назву моделі Ollama.")
    else:
        prompt = (
            "Ти — помічник студента. Відповідай українською, зрозуміло та структуровано. "
            "Спирайся на наданий матеріал. Якщо інформації немає, прямо зазнач це, а не вигадуй.\n\n"
            f"ЗАВДАННЯ: {TASKS[task]}\n\nНАВЧАЛЬНИЙ МАТЕРІАЛ:\n{material.strip()}"
        )
        if extra.strip():
            prompt += f"\n\nДОДАТКОВЕ УТОЧНЕННЯ:\n{extra.strip()}"
        try:
            with st.spinner("Модель обробляє матеріал. Перший запуск може тривати довше..."):
                start = time.perf_counter()
                answer = ask_ollama(model.strip(), prompt)
                elapsed = round(time.perf_counter() - start, 2)
            if not answer:
                st.warning("Модель повернула порожню відповідь. Спробуйте ще раз.")
            else:
                st.subheader("Результат")
                st.markdown(answer)
                st.caption(f"Час локальної обробки: {elapsed} с · Дія: {task} · Модель: {model}")
                EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
                new_file = not LOG_PATH.exists()
                with LOG_PATH.open("a", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    if new_file:
                        writer.writerow(["timestamp", "task", "model", "elapsed_seconds", "input_chars"])
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), task, model.strip(), elapsed, len(material)])
                st.success("Технічний запис додано до evidence/usage_log.csv. Текст матеріалу не зберігається.")
        except Exception as exc:
            st.error(f"Не вдалося виконати запит: {exc}")
