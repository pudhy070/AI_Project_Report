import customtkinter as ctk
from customtkinter import filedialog
import openai
import pypandoc
import fitz
from PIL import Image
import threading
import shutil
import os

OPENAI_API_KEY = "YOUR_OPENAI_API_KEY_HERE"
if OPENAI_API_KEY == "YOUR_OPENAI_API_KEY_HERE":
    print("경고: OpenAI API 키를 코드에 입력해야 합니다.")
else:
    openai.api_key = OPENAI_API_KEY

CJK_FONT_NAME = "Noto Sans CJK KR"

class AIPaperGeneratorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AI 프로젝트 보고서 생성기 v1.1 (Sia Version)")
        self.geometry("1200x800")

        self.current_pdf_path = None
        self.current_pdf_doc = None
        self.current_page_num = 0
        self.total_pages = 0

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.input_frame = ctk.CTkFrame(self)
        self.input_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.input_frame.grid_rowconfigure(5, weight=1)
        self.input_frame.grid_rowconfigure(6, weight=1)
        self.input_frame.grid_rowconfigure(7, weight=1)

        ctk.CTkLabel(self.input_frame, text="프로젝트 정보 입력", font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=0, padx=10, pady=(10, 5), sticky="w")
        
        self.title_entry = ctk.CTkEntry(self.input_frame, placeholder_text="보고서 제목")
        self.title_entry.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        
        self.author_entry = ctk.CTkEntry(self.input_frame, placeholder_text="작성자")
        self.author_entry.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        
        self.lang_menu = ctk.CTkOptionMenu(self.input_frame, values=["한국어", "English", "日本語"])
        self.lang_menu.grid(row=3, column=0, padx=10, pady=5, sticky="ew")
        
        ctk.CTkLabel(self.input_frame, text="프로젝트 상세 내용", font=ctk.CTkFont(size=14)).grid(row=4, column=0, padx=10, pady=(15, 0), sticky="w")
        
        self.topic_textbox = ctk.CTkTextbox(self.input_frame)
        self.topic_textbox.grid(row=5, column=0, padx=10, pady=5, sticky="nsew")
        self.topic_textbox.insert("1.0", "핵심 주제 및 개발 목표를 상세히 서술해주세요...")
        
        self.features_textbox = ctk.CTkTextbox(self.input_frame)
        self.features_textbox.grid(row=6, column=0, padx=10, pady=5, sticky="nsew")
        self.features_textbox.insert("1.0", "주요 기능들을 쉼표로 구분하여 나열해주세요...")
        
        self.stack_textbox = ctk.CTkTextbox(self.input_frame)
        self.stack_textbox.grid(row=7, column=0, padx=10, pady=5, sticky="nsew")
        self.stack_textbox.insert("1.0", "사용한 기술 스택 (프레임워크, 언어, 라이브러리 등)을 알려주세요...")
        
        self.generate_button = ctk.CTkButton(self.input_frame, text="프로젝트 보고서 생성", command=lambda: self.start_thread(self.generate_paper))
        self.generate_button.grid(row=8, column=0, padx=10, pady=20)

        self.preview_frame = ctk.CTkFrame(self)
        self.preview_frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        self.preview_frame.grid_rowconfigure(1, weight=1)
        self.preview_frame.grid_columnconfigure(0, weight=1)

        self.preview_controls = ctk.CTkFrame(self.preview_frame, fg_color="transparent")
        self.preview_controls.grid(row=0, column=0, padx=10, pady=5, sticky="ew")
        self.preview_controls.grid_columnconfigure(3, weight=1)

        self.prev_page_button = ctk.CTkButton(self.preview_controls, text="이전", command=self.go_to_previous_page, state="disabled", width=60)
        self.prev_page_button.grid(row=0, column=0, padx=5)

        self.page_label = ctk.CTkLabel(self.preview_controls, text="페이지 0 / 0")
        self.page_label.grid(row=0, column=1, padx=5)

        self.next_page_button = ctk.CTkButton(self.preview_controls, text="다음", command=self.go_to_next_page, state="disabled", width=60)
        self.next_page_button.grid(row=0, column=2, padx=5)
        
        self.download_button = ctk.CTkButton(self.preview_controls, text="다른 이름으로 저장...", command=self.save_pdf_as, state="disabled")
        self.download_button.grid(row=0, column=4, padx=5, sticky="e")

        self.preview_label = ctk.CTkLabel(self.preview_frame, text="PDF 미리보기가 여기에 표시됩니다.", text_color="gray50")
        self.preview_label.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        
        self.status_label = ctk.CTkLabel(self, text="준비 완료.", anchor="w")
        self.status_label.grid(row=1, column=0, columnspan=2, padx=10, pady=5, sticky="ew")

    def start_thread(self, target_function):
        self.generate_button.configure(state="disabled")
        thread = threading.Thread(target=target_function)
        thread.daemon = True
        thread.start()

    def re_enable_buttons(self):
        self.generate_button.configure(state="normal")
        
    def _get_lang_and_system_prompt(self, lang_menu):
        lang_map = {"한국어": "ko", "English": "en", "日本語": "ja"}
        lang_code = lang_map.get(lang_menu.get())
        
        system_prompts = {
            "ko": "당신은 주니어 개발자의 프로젝트 보고서 작성을 돕는 친절하고 유능한 시니어 개발자입니다. 당신의 설명은 전문적이면서도 이해하기 쉽고, 프로젝트의 강점을 부각시키는 긍정적인 톤을 유지해야 합니다. 딱딱한 학술적 말투 대신, 자연스러운 전문가의 말투를 사용해주세요. 모든 답변은 전문적인 한국어로 작성해야 합니다.",
            "en": "You are a friendly and competent senior developer helping a junior developer write a project report. Your explanations should be professional yet easy to understand, maintaining a positive tone that highlights the project's strengths. Use a natural, expert-like tone instead of stiff, academic language. All of your responses must be written in professional English.",
            "ja": "あなたは後輩開発者のプロジェクト報告書作成を手伝う、親切で有能なシニア開発者です。あなたの説明は専門的でありながらも理解しやすく、プロジェクトの長所を強調する肯定的なトーンを維持しなければなりません。堅苦しい学術的な口調ではなく、自然な専門家の口調を使用してください。すべての回答は、必ず専門的な日本語で作成しなければなりません。"
        }
        return lang_code, system_prompts.get(lang_code, system_prompts["ko"])

    def call_openai(self, system_prompt, user_prompt):
        if not openai.api_key or "YOUR_OPENAI_API_KEY_HERE" in openai.api_key:
            self.status_label.configure(text="오류: OpenAI API 키가 설정되지 않았습니다.")
            self.re_enable_buttons()
            return "API Key is not set."
        try:
            self.status_label.configure(text="AI가 보고서 초안을 작성 중입니다...")
            response = openai.chat.completions.create(
                model="gpt-4o", 
                messages=[
                    {"role": "system", "content": system_prompt}, 
                    {"role": "user", "content": user_prompt}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            self.status_label.configure(text=f"API 오류: {e}")
            self.re_enable_buttons()
            return f"An error occurred: {e}"

    def create_pdf(self, markdown_content, filename="output.pdf"):
        self.status_label.configure(text="PDF 파일 생성 중...")
        try:
            pypandoc.convert_text(
                markdown_content,
                'pdf',
                format='md',
                outputfile=filename,
                extra_args=[
                    '--pdf-engine=xelatex',
                    '--toc',
                    '-V', f'mainfont={CJK_FONT_NAME}',
                    '-V', 'geometry:margin=1in'
                ]
            )
            self.status_label.configure(text=f"'{filename}' 생성 완료!")
            return True
        except Exception as e:
            self.status_label.configure(text=f"PDF 생성 오류: {e}. LaTeX 또는 폰트 설치를 확인하세요.")
            print(f"Pandoc error details: {e}") 
            return False

    def generate_paper(self):
        title = self.title_entry.get()
        author = self.author_entry.get()
        topic = self.topic_textbox.get("1.0", "end-1c")
        features = self.features_textbox.get("1.0", "end-1c")
        stack = self.stack_textbox.get("1.0", "end-1c")
        
        if not all([title, author, topic, features, stack]):
            self.status_label.configure(text="오류: 모든 필드를 입력해주세요.")
            self.re_enable_buttons()
            return

        _, system_prompt = self._get_lang_and_system_prompt(self.lang_menu)

        sections = {
            "초록 (Abstract)": f"제가 진행한 프로젝트 보고서의 초록을 작성하려고 합니다. '{topic}'을 주제로 진행했고, 주요 기능은 '{features}', 기술 스택은 '{stack}'입니다. 이 내용을 바탕으로 프로젝트의 핵심과 의의를 잘 드러내는 흥미로운 초록을 작성해 주시겠어요?",
            "서론 (Introduction)": f"서론에서는 이 프로젝트를 왜 시작하게 됐는지 배경 설명이 필요해요. '{topic}'이라는 주제를 해결하기 위해 어떤 문제점을 발견했고, 우리 프로젝트가 왜 중요한 해결책이 될 수 있는지 설득력 있게 서론을 작성해주세요.",
            "기술적 배경 (Technical Background)": f"프로젝트에 사용된 기술 스택 '{stack}'에 대해 설명하는 부분이 필요합니다. 각 기술이 무엇인지 간단히 소개하고, 특히 우리 프로젝트에서 이 기술들을 선택한 것이 왜 탁월한 결정이었는지 그 이유를 명확하게 설명해주세요.",
            "구현 (Implementation)": f"핵심 기능 구현 과정을 보여주고 싶어요. 저희가 구현한 '{features}' 기능들 중에서 가장 인상적인 것 하나를 골라서, 어떤 과정을 통해 개발했는지 상세히 설명해주실 수 있나요? 이해를 돕기 위해 Python으로 작성된 간단한 예시 코드도 포함해주시면 좋겠습니다.",
            "결론 (Conclusion)": f"이제 보고서를 마무리할 결론이 필요합니다. 프로젝트 전체를 요약하면서 우리가 이룬 성과와 기여한 점을 강조해주세요. 그리고 앞으로 이 프로젝트가 어떻게 더 발전할 수 있을지 향후 방향성을 제시하면서 긍정적으로 마무리하고 싶습니다."
        }
        
        markdown_content = f'---\ntitle: "{title}"\nauthor: "{author}"\n---\n\n\\newpage\n\n'
        for sec_title, prompt in sections.items():
            self.status_label.configure(text=f"'{sec_title}' 섹션 생성 중...")
            content = self.call_openai(system_prompt, prompt)
            if "API Key is not set" in content or "An error occurred" in content:
                self.re_enable_buttons()
                return 
            markdown_content += f"## {sec_title}\n\n{content}\n\n"
        
        pdf_filename = "generated_paper.pdf"
        if self.create_pdf(markdown_content, pdf_filename):
            self.load_pdf_for_preview(pdf_filename)
        self.re_enable_buttons()

    def load_pdf_for_preview(self, pdf_path):
        self.status_label.configure(text="미리보기 로딩 중...")
        try:
            if self.current_pdf_doc:
                self.current_pdf_doc.close()
            self.current_pdf_path = pdf_path
            self.current_pdf_doc = fitz.open(pdf_path)
            self.total_pages = len(self.current_pdf_doc)
            self.show_page(0)
            self.download_button.configure(state="normal")
        except Exception as e:
            self.status_label.configure(text=f"미리보기 로딩 오류: {e}")
            self.download_button.configure(state="disabled")

    def show_page(self, page_num):
        if not self.current_pdf_doc or not (0 <= page_num < self.total_pages):
            return
        
        self.current_page_num = page_num
        page = self.current_pdf_doc.load_page(page_num)
        pix = page.get_pixmap(dpi=150)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        
        max_width = self.preview_frame.winfo_width() - 20
        max_height = self.preview_frame.winfo_height() - 70
        if max_width > 0 and max_height > 0:
            img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(img.width, img.height))
        self.preview_label.configure(image=ctk_img, text="")
        self.update_preview_controls()

    def update_preview_controls(self):
        self.page_label.configure(text=f"페이지 {self.current_page_num + 1} / {self.total_pages}")
        self.prev_page_button.configure(state="normal" if self.current_page_num > 0 else "disabled")
        self.next_page_button.configure(state="normal" if self.current_page_num < self.total_pages - 1 else "disabled")

    def go_to_previous_page(self):
        self.show_page(self.current_page_num - 1)

    def go_to_next_page(self):
        self.show_page(self.current_page_num + 1)
        
    def save_pdf_as(self):
        if not self.current_pdf_path:
            self.status_label.configure(text="저장할 PDF 파일이 없습니다.")
            return

        initial_filename = "프로젝트 보고서.pdf"
        title = self.title_entry.get()
        if title:
            initial_filename = f"{title}.pdf"
        
        save_path = filedialog.asksaveasfilename(
            initialfile=initial_filename,
            defaultextension=".pdf",
            filetypes=[("PDF Documents", "*.pdf")]
        )
        
        if save_path:
            try:
                shutil.copy(self.current_pdf_path, save_path)
                self.status_label.configure(text=f"파일 저장 완료: {save_path}")
            except Exception as e:
                self.status_label.configure(text=f"파일 저장 실패: {e}")

if __name__ == "__main__":
    app = AIPaperGeneratorApp()
    app.mainloop()