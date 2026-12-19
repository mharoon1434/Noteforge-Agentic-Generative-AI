# NoteForge Agentic and Generative AI: Mentor Guide

This guide explains every page of the app, step by step. You can follow it in order on your first visit.

**Live link:** https://noteforge-agentic-generative-ai-jxmt6uamv96tjappqmeykr.streamlit.app/

> **Before you start:** The app is hosted on a free service. The first visit may take about 30 seconds to wake up. Saved data may reset from time to time, so this is a demo, not a permanent system.

---

## 1. Creating an account and logging in

1. Open the link. You'll see two tabs: **Log in** and **Create account**.
2. Under **Create account**, enter a display name, a username and a password (at least 8 characters). Then click create.
3. You'll be logged in automatically. To log in later, use the **Log in** tab with the same username and password.

The app opens on the **Dashboard** after login.

---

## 2. Navigation (left sidebar)

The sidebar has a **Navigate** menu with these pages:

| Page | Purpose |
|---|---|
| Dashboard | Overview of your study activity |
| My Subjects | Create subjects and manage lectures |
| Lecture Studio | Turn photos, audio and documents into notes |
| AI Notes | Read, edit, listen to, export and reprocess notes |
| Quiz Center | Generate and take quizzes |
| Flashcards | Create and review flashcards |
| AI Study Assistant | Ask questions about a lecture |
| Exam Revision | Build a revision sheet across several lectures |
| Study Analytics | Charts of your activity and quiz results |
| Settings | Profile, password and AI information |

Click any name in the menu to switch pages. You can also use the shortcut buttons on the Dashboard.

---

## 3. Dashboard

The Dashboard gives you a summary at a glance:

- **Weekly study activity:** a chart of your recent sessions.
- **Subject progress:** each subject with its number of notes and the percentage of lectures covered.
- **Quick actions:** buttons that jump to Lecture Studio, Quiz Center, Flashcards and Exam Revision.
- **Recent activity:** your latest actions, such as creating a subject or generating notes.
- **Recently generated notes:** links to your newest notes.

If you're new, the Dashboard will show "No subjects yet." Start with My Subjects.

---

## 4. My Subjects

This page organises your work into subjects, such as "Physics" or "Operating Systems". Each subject contains lectures, and each lecture contains notes.

### Create a subject
1. Open **➕ Create a subject**.
2. Enter a **Subject name** (required) and an optional **Description**.
3. Click **Create subject**.

### Add a lecture to a subject
1. Expand **Details, lectures and edits** under a subject.
2. Use the **Add a lecture** form and enter a title.
3. Click to add. The lecture appears in the list.

### Manage a lecture (edit or delete)
Each lecture is shown as a card with the date it was added and the date it was last changed.

1. Click the **Manage** switch on the lecture's card.
2. **Edit:** change the **Lecture title** or pick a different **Subject**, then click **Save lecture**. Any notes linked to the lecture move with it.
3. **Delete:** tick **I understand this deletes the lecture and its uploaded files**, then click **Delete lecture**.
   - The lecture and its uploaded files are removed.
   - Its notes are kept, but they are no longer linked to a lecture.

---

## 5. Lecture Studio (main feature)

This is where AI turns your study material into structured notes.

### Step by step
1. **Choose the subject** and enter a **Lecture title**, for example "Newton's Second Law".
2. **Choose the output language** (English or Urdu).
3. **Choose a processing mode:**

   | Mode | What you upload | Best for |
   |---|---|---|
   | **Mode A: Image to Notes** | Board or whiteboard photos (JPG, PNG, WEBP) | Notes from written board work |
   | **Mode B: Audio to Notes** | A lecture recording (MP3, WAV, AAC, OGG, FLAC, AIFF) | Notes from what the teacher said |
   | **Mode C: Combined** | At least one photo and one audio file | The most complete notes (default) |
   | **Mode D: Documents Only** | At least one PDF, DOCX or TXT file | Notes from slides, handouts or textbook pages |

4. **Upload your files.** Each upload area shows a preview of what you added.
5. The **Generate study notes** button stays locked until the files for your chosen mode are uploaded. A message tells you what is missing.
6. Click **Generate study notes**.

### What you'll see while it works
- A **progress bar** with four steps: checking files, sending to Gemini, writing notes, and saving.
- The notes **appear on the page as they are written**, with a word count.
- If the AI service is busy, the app waits and retries automatically. If it still can't finish, you'll see a message asking you to wait a minute and press **Try again**. Your uploads are kept.

### Review the draft
When generation finishes, the notes appear in a draft area with two tabs:
- **📖 Preview:** the formatted notes, with headings, lists and math.
- **✏️ Edit:** the raw text. Change anything you want here.

Then choose one of these:
- **💾 Save notes:** saves the notes to the subject and lecture.
- **🔁 Try again:** generates a new version using the same lecture and files. It doesn't create a duplicate lecture.
- **🗑️ Discard draft:** deletes the unsaved draft and its lecture.

---

## 6. AI Notes

This page lists every saved note. Use the **subject filter** and the **search box** to find one, then choose it from the **Note** dropdown.

Each note has four tabs:

1. **📖 Read:** the formatted notes.
2. **✏️ Edit:** change the title or the text, then click **Save changes**.
3. **🔊 Listen:** choose **English** or **Urdu**, then click **Generate audio** to hear the notes read aloud.
4. **⚙️ Actions:**
   - **Copy notes:** a box you can copy from.
   - **Download as PDF:** saves the note as a PDF file.
   - **Reprocess notes:** runs the AI again on the original uploaded files. Use this if the first result wasn't good.
   - **Delete note:** tick the confirmation box first, then delete.

---

## 7. Quiz Center

Create quizzes from your notes to test yourself.

1. Choose the note (or lecture) you want to be quizzed on.
2. Choose a **Difficulty** level.
3. Click **🧪 Generate quiz**.
4. Answer the questions. Each question is a multiple-choice question.
5. Submit to see your score.
6. Your past attempts appear under **Previous attempts**. Click **Start a new quiz** to try again with fresh questions.

Your scores feed into the **Quiz performance** chart in Study Analytics.

---

## 8. Flashcards

Turn your notes into flashcards for quick revision.

1. Choose a note from the dropdown.
2. Click **✨ Generate flashcards**. A spinner shows while the cards are created.
3. Review the cards. Use the filter if you want to see only some of them.
4. Click **⬇️ Download flashcards as PDF** to print them.

If a note has no flashcards yet, you'll see "Generate notes first" or "No flashcards match this filter yet."

---

## 9. AI Study Assistant

Ask questions about a specific lecture, like a tutor who has read your notes.

1. Choose a note from the dropdown.
2. Type your question in the box at the bottom, for example *"Compare kinetic and potential energy"*.
3. The answer appears in the chat. Your conversation with that note is saved, so you can come back to it later.

Use this for explanations, comparisons and clarifications that go beyond the notes.

---

## 10. Exam Revision

Build one revision sheet across several lectures before an exam.

1. Choose a **Subject**.
2. Under **Lectures to revise**, select the lectures you want to cover. You can pick several.
3. Click **🎯 Generate revision sheet**.
4. Read the sheet on the page. Download it as a PDF if you want to print it.

---

## 11. Study Analytics

Charts that show how you're studying:

- **Subject activity:** which subjects you work on most.
- **Weekly activity:** your study sessions by day.
- **Quiz performance over time:** your scores across quiz attempts. This appears after you complete a quiz.
- **Learning activity mix:** how your time is split between notes, quizzes, flashcards and other activities.

The charts fill in as you use the app. If you see "Create subjects to see subject activity" or "Complete a quiz to see your performance trend," that's normal for a new account.

---

## 12. Settings

- **Profile:** change your **Display name**, then click **Save profile**. Your username cannot be changed.
- **Change password:** enter your current password and a new one (at least 8 characters), then click **Update password**.
- **AI configuration:** shows which Gemini model is in use and the number of AI requests allowed per session. This is set by the app owner.

---

## Supported files

| Type | Formats |
|---|---|
| Images | JPG, PNG, WEBP |
| Audio | MP3, WAV, AAC, OGG, FLAC, AIFF |
| Documents | PDF, DOCX, TXT |

Each file has a size limit. Very large files may fail to upload.

---

## Troubleshooting

| What you see | What to do |
|---|---|
| "Gemini is busy right now because of high demand" | Wait a minute, then press **Try again**. Your files are saved. |
| Generate button is grey | Upload the files required for your chosen mode. |
| "Enter a lecture title" | Type a title before generating. |
| Session AI limit reached | Log out and log back in, or wait for the limit to reset. |
| The app takes a while to open | The free server was asleep. Wait about 30 seconds and refresh. |
| Old data is missing | Free hosting may reset stored data. This is expected for a demo. |

---

## Feedback

Please note anything that is confusing, broken or missing, and share it with the developer. Your feedback helps improve the next version.
