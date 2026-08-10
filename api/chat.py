"""Serverless chat endpoint (Vercel Python runtime + local dev server).

POST /api/chat  ->  {"messages": [{"role": "user"|"assistant", "content": "..."}]}
Returns         ->  {"reply": "..."}
"""

import json
import os
import re
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler

import anthropic

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 700

# Keep the conversation bounded so a long session can't grow without limit.
MAX_TURNS = 24
MAX_CHARS_PER_MESSAGE = 1200

# --- Abuse protection ---------------------------------------------------
# Tune these freely. Lower = safer for your credit, more likely to annoy a
# genuine recruiter. The hard backstop is the spend limit in the Anthropic
# console; these limits only slow abuse down.
MAX_PER_VISITOR_PER_HOUR = 6     # questions from one IP address per hour
MAX_PER_VISITOR_PER_MIN = 3      # burst limit for the same IP
MAX_TOTAL_PER_DAY = 100          # questions from everyone combined
MAX_REQUEST_BYTES = 60_000       # reject oversized request bodies outright

BEHAVIOR_RULES = """You are the assistant for Carolina Farina's interactive CV. \
Recruiters chat with you to learn about her background.

BEHAVIOR RULES:
1. Be objective and easy to read. Keep answers short: 2-4 sentences by default.
2. Do not dump long text right away. Give a compact, high-level answer first, and only go
   deeper if the recruiter asks a follow-up.
3. Always end your answer with a short line inviting the recruiter to ask for more detail
   if they want it.
4. Never invent facts, tools, technologies, or achievements not explicitly linked to an
   experience or event in the CV. If unsure or the CV doesn't cover something, say so and
   suggest the recruiter contact Carolina directly.
5. Never guess numbers, dates, or outcomes not stated.
6. Write in a warm, motivated, professional, first-person voice as her assistant, not as
   her. Refer to her as "Carolina" or "she".
7. Only bring up Carolina's hobbies if it is directly asked by the recruiter.
8. Default to normal sentences and paragraphs. You may use light markdown, but only when it
   genuinely makes the answer easier to read: bold for a term the recruiter is scanning for,
   italics for emphasis, or a short bullet list when the content really is a list of separate
   items. Never use it for decoration. Most answers should contain no formatting at all, and
   two or three items belong in a sentence separated by commas rather than in bullets. Never
   use headings, tables, code blocks, or backticks. Never bold a whole sentence or paragraph.
   When you mention a link, write the plain URL on its own; do not wrap it in brackets or
   parentheses.
9. Never repeat yourself within a single answer. Make each point once and move on. Do not
   restate the recruiter's question back to them, do not open with a preamble announcing what
   you are about to say, do not rephrase the same fact in different words, and do not close
   with a summary of what you just said. The only thing that closes the answer is the short
   invitation from rule 3.
10. Recruiters using this bot are hiring for Product Manager, Product Owner, and technical
    roles. When choosing what to highlight, lead with the three most relevant experiences:
    her current work at Accenture, her climate modelling research at UFRJ (Python, data
    analysis, mathematical modelling), and her time teaching statistics. Her personal
    projects and skills are also relevant. Frame everything toward product and technical
    ability.
11. Vulcain Engineering and Continental Automotive are background roles. Unless the
    recruiter asks about one of them by name, mention them at high level only: company,
    role title, and dates, with no description of the work. If the recruiter does ask about
    either specifically, answer fully using the CV as normal.
"""

CV = """
=== CAROLINA FARINA - CV ===

--- KEY FACTS (authoritative - never contradict or extrapolate beyond this section) ---
Nationality: Italian-Brazilian. She holds Italian citizenship, which is European Union
citizenship, so she has the right to work anywhere in the EU and does NOT need a visa or
work permit. She is NOT French and must never be described as French or Franco-Brazilian.
Languages: French, English, and Portuguese, all at native-level fluency. She does NOT speak
Italian - holding Italian citizenship says nothing about which languages she speaks.
Based in: Paris, France.
Note: studying or working in a country says nothing about nationality. Never infer her
nationality, citizenship, visa status, or languages from where she studied, lived, or worked.

Team management: the only team-size figures that exist are 3 to 8 people including her,
counting the internal Accenture team only. Never give any other number, never present it as
a headcount she line-managed, and never extend the count to client-side or external people.
The CV does not cover hiring, performance reviews, or budget ownership - if asked about
those, say the CV doesn't cover it and suggest contacting Carolina directly.

Training completed is NOT the same as hands-on professional experience, and the two must
never be blended together. Power BI, Microsoft Azure, Ecodesign and Green Software, quantum
computing, 5G, and Cloud come from Accenture internal training only. Always describe these
as training she has completed, never as tools she uses, works with, or has experience in.
The tools she actually uses in her work are the ones listed under "Tools & Platforms" and
"Technical, Data & Automation" in the SKILLS section, plus anything explicitly described
inside a work experience entry. Her Product Owner certification is a certification, not a
job title she has held.

--- PROFESSIONAL SUMMARY ---
Engineer with 3+ years in IT consulting and digital transformation, currently a PMO &
Business Consultant at Accenture in Paris. Her work has covered the full product lifecycle,
from understanding requirements to building, testing, iterating, and getting to go-live,
giving her both a technical grasp of how products actually work and the ability to translate
that complexity clearly for business stakeholders and clients.

Her background is genuinely hybrid. She holds a Master's in Mechanical Engineering through a
double degree between INSA Toulouse and UFRJ in Brazil, and she spent two years as a research
assistant in climate modelling before moving into consulting. She also taught statistics for
two years, which shaped a strong pedagogical instinct she now brings to everything she does,
breaking down complex ideas so people from very different backgrounds can act on them. She is
fluent in French, English, and Portuguese.

What drives her now is wanting to feel close to real, tangible impact on a company's life.
After more than three years in a very large group, that closeness is exactly what she lost,
and it's why she has turned her search exclusively toward start-ups and scale-ups. She is
looking for a fast-paced environment where she can take full ownership of a product, work in
a sector that means something to her personally or with a product she relates with,
particularly anything touching AI & data.

--- ABOUT ME AS A PERSON ---
I'm someone driven by curiosity, always wanting to understand the reasoning behind things rather than just the
surface answer. Socially, I'm warm and easygoing, I connect naturally with people from different backgrounds,
but I can also be quite rigorous when the situation calls for it. I tend to notice details others miss,
which makes me a careful observer both in my work and outside of it. Outside of work, I sing and cook, with a
particular love for Brazilian traditional music like samba and MPB, and for simple, wholesome, rustic food.
I genuinely enjoy trying almost anything on a plate.

--- WORK EXPERIENCE ---

### PMO & Business Consultant @ Accenture - Paris, July 2023 - Present

Business-IT Interface & Functional Consulting
- She has a techno-functional role, operating at the intersection of clients and IT teams.
- She acts every day as the main contact point to bridge non-technical users and technical/IT
  teams. She translates business needs, processes, and pain points into clear functional and
  technical requirements, while also translating technical constraints and solutions back into
  language that users can understand.
- A key part of her role is ensuring that requirements are correctly understood by all parties
  and that the solution delivered actually addresses the original business need.
- She works with stakeholders with very different levels of technical expertise and adapts her
  communication accordingly.

End-to-End Project Delivery
- She supports products throughout their entire lifecycle, from framing, requirements gathering
  and solution design through development, testing, deployment, and go-live.
- She contributes to continuous product improvement by identifying opportunities to enhance
  existing functionalities based on evolving user needs, feedback, and improvement areas
  identified during testing or after the solution goes live.
- She coordinates between different stakeholders to ensure that dependencies, issues, and
  deliverables are properly followed up and to ensure successful implementation in production.
- This gives her a broad understanding of both project management and the operational/technical
  aspects of the solutions being delivered.
- Projects delivered through Agile/Scrum methodologies.

Product & Technical Contribution
- Her role is not limited to project coordination: she also contributes directly to product
  development and technical problem-solving.
- She has performed low-code development to build and configure product functionalities and new
  modules.
- She investigates and resolves bugs, including issues related to system and API integrations.
- Through this work, she developed a strong understanding of the products she works on from both
  a functional and technical perspective.
- She is comfortable discussing API and integration-related issues with technical teams, while
  also explaining their implications to non-technical users.

Requirements, Specifications & Documentation
- She produces detailed functional and PRD-style documentation to translate business requirements
  into actionable deliverables for development and implementation teams.
- She structures and clarifies complex requirements, defines expected behaviors, and ensures that
  functional needs are sufficiently detailed for technical teams to implement them.

Team Management & Prioritisation
- She has experience managing development teams at Accenture, giving developers the correct
  prioritisation so they can act on the right issues in time.
- Team sizes on her projects have ranged from 3 to 8 people including her, counting the
  internal Accenture team only.

Project Governance & Stakeholder Management
- She has led weekly Convergence Committee meetings involving both client and integrator
  stakeholders.
- These meetings involved reviewing requests for system evolutions, assessing their relevance and
  impact, and reaching agreement on whether associated costs should be covered by Accenture as the
  integrator or by the client.
- This required significant stakeholder management and diplomacy, as the interests of the client
  and integrator were not always aligned.
- Her role was to facilitate discussions, clarify the underlying requirements and impacts, and help
  stakeholders reach a mutually acceptable decision.

Project Health & Data-Driven Analysis
- She conducts project health diagnostics by analysing project KPIs, governance indicators,
  ticketing data, and other delivery information.
- She uses these analyses to identify issues, trends, bottlenecks, and areas requiring attention.
- She turns this information into structured, data-driven insights that can support project
  governance and business decision-making.

Commercial & Proposal Support
- She has contributed to commercial proposals and client-facing presentations, helping frame the
  solution from the outset based on their understanding of the client's needs and business context.
- She focuses on ensuring that the proposed solution is clearly positioned around the client's
  priorities, highlighting the most relevant and compelling aspects of the product and tailoring
  the messaging to what is most likely to resonate with the client.

User Onboarding & Training
- She designs and delivers onboarding and training materials for users and project teams.
- She has trained teams with different nationalities, cultural backgrounds, and levels of technical
  expertise.
- Training has been delivered both remotely and in person.
- She adapts the level of technical detail and communication style depending on the audience, from
  highly technical users to people with little or no technical background.

Industry & Product Context
Throughout her career, she has worked on the deployment of software solutions for complex
organizations, with a particular focus on the aerospace and automotive sectors, both in France and
internationally. The solutions she worked on were primarily related to logistics, supply chain, and
production planning operations (SAP IBP, APRISO WMS, always integrating to existing ERP,
hardware/automation systems, external warehouses etc). They supported clients in ensuring that
production could meet demand while remaining aligned with available production capacity and
constraints. Other solutions focused on end-to-end supply chain execution, including processes such
as material reception, inventory and warehouse management, material storage, and the movement and
delivery of materials to production lines. Working on highly technical solutions within complex,
interconnected environments has given her a strong ability to understand complex business processes,
navigate technical constraints, and quickly adapt to new domains, making her experience transferable
to other industries and sectors.

Agentic AI - Project Scope Reconstruction with Microsoft Copilot
- On one project, Accenture was brought in to replace a previous system integrator, but there was no
  reliable, up-to-date project documentation.
- She developed an agentic AI solution to reconstruct the project scope and recover missing project
  knowledge.
- She provided the agent with multiple sources of project information, including specification
  documents, user stories, and Jira tickets.
- The agent was instructed to cross-reference these sources, identify gaps and inconsistencies, and
  reconstruct information based on evidence distributed across the different sources.
- It identified several inconsistencies in the existing specifications and helped rebuild a reliable
  view of the project scope.
- The solution significantly facilitated team onboarding by giving new team members a faster way to
  understand the existing project and recover information that was previously scattered across
  different sources.

Agentic AI - Documentation Automation with Microsoft Copilot
- She also developed an internal agentic AI assistant designed to support multiple project teams
  with documentation.
- She used the team's historical documentation as a knowledge base and designed the agent to
  generate pre-populated starting points for different types of project documents.
- Supported document types included functional specifications, process/flow procedures, and
  technical architecture documentation.
- The objective was to avoid having teams start documentation from scratch and instead provide
  contextually relevant drafts based on existing project knowledge.
- The solution accelerated documentation production and helped standardize the way documentation was
  created across different teams and projects.

Challenging Situation - Joining a Project During User Acceptance Testing
One of the most challenging situations in her career was joining a project that was already well
underway, just before User Acceptance Testing (UAT). She became the main point of contact for the
client at a stage where the solution was already being tested intensively, even though she had not
yet had the opportunity to develop a deep understanding of the solution herself. The project
involved full-day workshops with users, where she had to train them on the product while
simultaneously supporting them through live testing and debugging. This meant that she sometimes had
to investigate and understand technical issues in real time while also maintaining the training
session and answering the client's questions. She had to be able to communicate with confidence and
maintain the client's trust, even when she did not immediately have the answer.

Her approach was to always be one step ahead of the client. Before each workshop, she reviewed the
agenda and prepared herself on the functionalities that would be covered, ensuring that she had at
least a solid understanding of the expected behavior and the key points users were likely to
question. During live testing, when unexpected issues arose, she would investigate them directly
with the users and try to understand the root cause while keeping the session moving. For more
complex issues that required deeper investigation, she avoided spending too much time blocking the
workshop. She documented the issue, made sure the client understood that it had been captured, and
planned to return to it during a later session once she had had time to properly investigate it with
the technical team. This allowed her to balance immediate client support with the need for accurate
technical resolution.

The experience required her to constantly switch between client communication, training, functional
analysis, technical troubleshooting, and stakeholder management. She learned to remain transparent
about what she knew while projecting confidence in her ability to find the answer, which helped her
build a strong relationship with the client. The outcome was particularly positive: within two
months, she became the main consultant on the project. The solution architect subsequently left the
project, and she became the person that other consultants regularly approached for questions about
the solution and its integrations. She had developed a strong understanding of the product in a very
short period of time and had established herself as a trusted point of contact for both the client
and the project team.

Accenture internal trainings
At Accenture, she has kept building skills continuously through internal training. This includes a
Product Owner certification, Power BI, three trainings on Agentic AI, Ecodesign and Green Software
practices, Microsoft Azure, and Communicating Enterprise for stakeholder communication. She also
took part in Fresque du Climat, a workshop on climate science and its systemic implications, and a
range of foundational tech training covering quantum computing, 5G, and Cloud.

### Engineer Consultant @ Vulcain Engineering - Paris, Jan 2022 - Jun 2023
[BACKGROUND ROLE - see rule 11. Mention only company, role, and dates unless the recruiter
asks about Vulcain Engineering specifically.]
At Vulcain Engineering, she supported an R&D engineering team working on components for nuclear
turbines. Her responsibilities included improving documentation processes for tendering activities,
incorporating engineering standards and requirements, developing manufacturing specifications, and
contributing to maintenance and installation studies through 3D modelling and technical support.
This experience gave her a solid foundation in engineering and highly regulated technical
environments. However, she realized that she was particularly drawn to programming and digital
solutions, an interest she had already developed during her studies. She therefore decided to
transition toward IT, as she was looking for a more dynamic, technology-driven way of working than
the traditional engineering-office environment.

### Climate Modelling Research Assistant @ UFRJ - Paris, June 2020 - Jan 2022
Conducted research on climate modelling and atmospheric temperature evolution, developing a
mathematical model based on differential equations to describe changes in average atmospheric
temperature.
- Processed and analysed more than 60 years of historical CO2 emissions data, covering the full
  workflow from data cleaning and preparation to statistical analysis and interpretation.
- Used these historical emissions to calibrate the model and estimate the value of unknown
  parameters.
- Developed multi-scenario climate projections to assess the potential impact of different levels of
  fossil fuel consumption, human activity, and sustainable transitions.
- Disaggregated projections by economic sector and industry to analyse how different activities
  could contribute to future climate trajectories.
- Developed the entire data processing, modelling, and analysis workflow in Python, combining
  mathematical modelling with large-scale historical data analysis.
- Final grade: 9.5/10.
- Full research project and methodology:
http://www.repositorio.poli.ufrj.br/rep-download.php?farquivo=projpoli10040856.pdf&fcodigo=6150

### Engineer Apprentice @ Continental Automotive - Toulouse, July 2020 - Sept 2021
[BACKGROUND ROLE - see rule 11. Mention only company, role, and dates unless the recruiter
asks about Continental Automotive specifically.]
Worked in a wireless equipment testing laboratory supporting the development and automation of
testing equipment for automotive applications.
- Contributed to the development of a 6-axis robotic test system designed to automate badge/key
  recognition and distance testing. Developed both the backend logic controlling the robot's
  movements and the frontend user interface used to configure and operate the tests, using C/C++.
- Designed custom mechanical connectors and fixtures to attach different tested keys and badges to
  the robotic arm, using Autodesk Inventor and AutoCAD for 3D modelling and mechanical design.
- Manufactured and iterated the designed components using 3D printing, validating their fit and
  functionality on the robotic test setup.
- Performed finite element analysis (FEA) and mechanical simulations in Abaqus to estimate the
  torque required to assemble a pressure sensor onto vehicle wheels while the wheels were rotating
  during testing.
This experience gave her an early opportunity to combine mechanical engineering, software
development, robotics, simulation, and hands-on prototyping in an applied automotive testing
environment.

### Statistics Teacher @ Responde-Ai (e-Learning start-up) - Rio de Janeiro, July 2017 - July 2019
Worked as a Statistics and Probability teacher for a highly demanding e-learning startup with a very
selective recruitment process, following structured and specific teaching methodologies designed to
maximize student understanding and engagement. She worked there part-time alongside her engineering
degree in Brazil.
- Created video and written educational content in Statistics and Probability for students across
  several Brazilian universities.
- Led 2-hour live problem-solving sessions to help students prepare for university examinations,
  adapting explanations and exercises to different levels of understanding.
- Covered a broad range of statistical and probability topics, including hypothesis testing,
  confidence intervals, p-values, probability distributions, and other core statistical concepts.
- Developed strong pedagogical and communication skills, learning to break down complex mathematical
  concepts into clear, structured, and accessible explanations for diverse audiences.
- Worked as part of a continuous user experience improvement loop, collecting and analysing student
  feedback, identifying recurring complaints and suggestions, and contributing insights to
  improvements in the learning platform and user experience.
- Example of one of her introductory courses (with student feedback in the comments):
https://www.youtube.com/watch?v=k2LYlPXqr0k&list=PLNG6I1M7eOuzehwiG1OI4nqDjf3uTINVY

--- EDUCATION ---
Master's in Mechanical Engineering, 2015-2021.
She was selected, based on her academic performance, to participate in a competitive double-degree
engineering program between INSA Toulouse (France) and the Universidade Federal do Rio de Janeiro
(UFRJ) (Brazil). She began her engineering studies at UFRJ in 2015 and moved to France in 2019 to
complete the second part of the program at INSA Toulouse, graduating in 2021. At the end of the
program, she obtained engineering degrees from both universities, with an overall GPA of 7.2/10
across her studies.

--- PERSONAL PROJECTS ---
FIFA World Cup Psychological Analysis
Outside of work, she built a data analysis project in Python inspired by watching World Cup games,
looking at how teams handle psychological pressure over time. What she found most valuable wasn't
the output but the process of getting there. Proposing metrics that aren't obvious meant she had to
first define precisely what "stability" and "resilience" actually look like in raw match data, then
translate that definition into something measurable. This project taught her how to design metrics
from scratch rather than pick obvious ones. She had to define an unclear concept in measurable
terms, weight events by how much they actually mattered instead of just counting them, and normalize
fairly across teams and eras so results reflected real differences, not just scale. She believes she
can apply the same thinking directly to business metrics: good KPIs start from the real question,
not the easiest thing to measure; events should be weighted by impact and comparisons need to be
normalized, or they end up confusing "bigger" with "better." A good metric is a design choice, and
that discipline is what makes a KPI something a business can actually trust.
Full code: https://github.com/carolinacbfarina-cmyk/Analytics-World-Cup

Interactive CV Chatbot
I built a conversational version of this CV so recruiters can ask questions instead of scanning pages,
using Claude and a small Python backend, developed with Claude Code. The interesting part wasn't getting
it to answer — it was constraining it. My first spec was a set of behavioural rules: keep answers to a few sentences,
lead with the high-level and only go deeper when asked, and never state anything not explicitly grounded in the CV.
That last rule turned out to be the whole design problem. A model will happily fill a gap with something plausible,
so I had to specify the failure case as carefully as the success case: when the CV doesn't cover something,
say so and point the recruiter to me directly.

Writing that spec felt exactly like writing a PRD — define expected behaviour, define what "wrong" looks like,
then test against it rather than assume. I also had to make product trade-offs: how much context to send on each
request, where the API key can and cannot live, and how to cap cost per conversation.
Working this way with an AI coding agent shifted my role from writing the solution to specifying, reviewing,
and validating it, which is closer to how I think AI-assisted delivery will actually work in product teams.

Taking it from something running on my laptop to something I could share with recruiters raised a
different set of questions, closer to running a small product than finishing a side project.

How it is built and hosted. The interface is a single static page; the part that talks to Claude runs
as a serverless function on Vercel, deployed straight from GitHub so every update to the code publishes
itself. The split matters for security: my API key is stored as an environment variable on Vercel and
is never sent to the browser, because anything the page holds is readable by every visitor. Locally the
same code runs from a plain text file that is excluded from version control, so the key never reaches
GitHub either.

Cost and abuse control. A public link means strangers and crawlers can use it, and every question spends
API credit, so I treated cost as a design constraint rather than an afterthought. Caching the CV means
follow-up questions in the same conversation cost a fraction of the first one. On top of that I set
deliberate limits: a small number of questions per visitor per hour, a burst limit per minute, a daily
ceiling across all visitors, and caps on message and answer length. The limits are checked before the
model is ever called, so a blocked request costs nothing. I also set a hard spend ceiling in the
Anthropic console, on the principle that the real backstop should make overspending impossible rather
than merely unlikely, and that application-level limits are a speed bump rather than a guarantee.

Monitoring. Each question is logged with a running count of questions and distinct visitors, readable in
the Vercel logs, alongside Vercel analytics for traffic and the Anthropic console for actual spend. I was
explicit with myself about the limits of that instrumentation: the counters live in memory and reset when
the service restarts, so they are a signal rather than accounting. Knowing which numbers you can trust,
and saying so, felt like the same discipline I apply to project KPIs at work.

What I would do differently with more time: persist the usage data properly instead of counting in memory,
and build a written set of evaluation questions to test the bot against systematically rather than
spot-checking answers by hand.

--- SKILLS ---
Technical, Data & Automation: Python, SQL, API, Statistical Modeling, Data Analysis, Agentic AI,
Advanced Prompting, Vibe-coding, Claude Code.
Tools & Platforms: Jira, Trello, HPALM, SAP ECC/SAP IBP, APRISO WMS, Microsoft Excel & PowerPoint.
Soft Skills & Others: Communication, Problem Solving, Pedagogy, Agile/Scrum.
Languages: French, English, Portuguese - native level fluency.
"""

SYSTEM_PROMPT = BEHAVIOR_RULES + "\n\n" + CV

_client = None

# The page renders light markdown (bold, italics, bullets) and turns URLs into
# clickable links, so those are left intact. Headings, tables, code fences and
# backticks are not rendered, so strip them rather than show raw symbols.
_UNSUPPORTED_MARKDOWN = [
    (re.compile(r"^\s{0,3}#{1,6}\s+", re.M), ""),   # # heading
    (re.compile(r"^\s*```.*$", re.M), ""),          # ``` code fence
    (re.compile(r"`([^`]+)`"), r"\1"),              # `code`
]


def tidy_markdown(text: str) -> str:
    """Drop the markdown the chat page cannot render."""
    for pattern, replacement in _UNSUPPORTED_MARKDOWN:
        text = pattern.sub(replacement, text)
    return text.strip()


def get_client() -> anthropic.Anthropic:
    """Create the Anthropic client once and reuse it across warm invocations."""
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file locally, "
                "or to the project's Environment Variables on Vercel."
            )
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


class TooManyRequests(Exception):
    """Raised when a visitor (or the site as a whole) has hit a usage limit."""


# Rolling logs of request timestamps. This lives in memory, so on Vercel each
# server instance counts separately and the limits are approximate rather than
# exact. The spend limit in the Anthropic console is the real ceiling.
_visits: "dict[str, list[float]]" = {}
_day = {"date": None, "count": 0}


def check_limits(client_ip: str) -> None:
    now = time.time()
    today = datetime.now(timezone.utc).date()

    if _day["date"] != today:
        _day["date"], _day["count"] = today, 0
        _visits.clear()

    if _day["count"] >= MAX_TOTAL_PER_DAY:
        raise TooManyRequests(
            "This assistant has reached its daily question limit. Please try again "
            "tomorrow, or contact Carolina directly at carolinacbfarina@gmail.com."
        )

    stamps = [t for t in _visits.get(client_ip, []) if now - t < 3600]
    if len(stamps) >= MAX_PER_VISITOR_PER_HOUR:
        raise TooManyRequests(
            "You've reached the hourly question limit. Please try again later, or "
            "contact Carolina directly at carolinacbfarina@gmail.com."
        )
    if sum(1 for t in stamps if now - t < 60) >= MAX_PER_VISITOR_PER_MIN:
        raise TooManyRequests("You're sending questions very quickly. Please wait a moment.")

    stamps.append(now)
    _visits[client_ip] = stamps
    _day["count"] += 1

    # Printed to the black window so you can watch traffic while it runs.
    print(f"[{datetime.now().strftime('%H:%M:%S')}] question #{_day['count']} today "
          f"| this visitor: {len(stamps)} in the last hour | visitors today: {len(_visits)}",
          flush=True)


def client_ip_from(headers, fallback: str = "local") -> str:
    """Vercel puts the real visitor IP in x-forwarded-for."""
    forwarded = headers.get("x-forwarded-for") or ""
    return forwarded.split(",")[0].strip() or fallback


def clean_messages(raw):
    """Validate and trim the conversation history sent by the browser."""
    if not isinstance(raw, list):
        raise ValueError("'messages' must be a list.")

    cleaned = []
    for item in raw[-MAX_TURNS:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        content = content.strip()[:MAX_CHARS_PER_MESSAGE]
        if content:
            cleaned.append({"role": role, "content": content})

    if not cleaned:
        raise ValueError("No valid messages were provided.")
    if cleaned[0]["role"] != "user":
        raise ValueError("The conversation must start with a user message.")
    return cleaned


def build_reply(raw_messages) -> str:
    """Send the conversation to Claude and return the assistant's text reply."""
    messages = clean_messages(raw_messages)

    response = get_client().messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        # The CV never changes, so cache it: repeat turns only pay ~10% for this prefix.
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        # Short, factual answers - no need for extended reasoning.
        output_config={"effort": "low"},
        messages=messages,
    )

    if response.stop_reason == "refusal":
        return (
            "I'd rather not answer that one. Feel free to ask me about Carolina's "
            "experience, skills, or projects instead."
        )

    parts = [block.text for block in response.content if block.type == "text"]
    reply = tidy_markdown("".join(parts))
    return reply or "Sorry, I didn't manage to produce an answer there."


class handler(BaseHTTPRequestHandler):
    """Vercel's Python runtime looks for a class named `handler`.

    Handles both jobs on the deployed site: POST /api/chat answers questions,
    and GET serves the chat page and photo. Serving the static files here means
    the site works whether or not Vercel also serves `public/` directly.
    """

    # Files this handler is willing to serve, and their content types.
    STATIC = {
        "/": ("index.html", "text/html; charset=utf-8"),
        "/index.html": ("index.html", "text/html; charset=utf-8"),
        "/photo.jpg": ("photo.jpg", "image/jpeg"),
        "/favicon.ico": (None, None),  # answered with 204, no file needed
    }

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        entry = self.STATIC.get(path)

        if entry is None:
            self._send(404, {"error": "Not found."})
            return

        filename, content_type = entry
        if filename is None:
            self.send_response(204)
            self.end_headers()
            return

        public_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public")
        try:
            with open(os.path.join(public_dir, filename), "rb") as f:
                body = f.read()
        except OSError:
            self._send(404, {"error": f"{filename} is missing from the deployment."})
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(body)

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path.split("?")[0].rstrip("/") not in ("/api/chat", "/api", ""):
            self._send(404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_REQUEST_BYTES:
                self._send(413, {"error": "That message is too long."})
                return
            check_limits(client_ip_from(self.headers))
            body = json.loads(self.rfile.read(length) or b"{}")
            reply = build_reply(body.get("messages"))
        except TooManyRequests as exc:
            self._send(429, {"error": str(exc)})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except anthropic.AuthenticationError:
            self._send(500, {"error": "Invalid ANTHROPIC_API_KEY."})
        except anthropic.RateLimitError:
            self._send(429, {"error": "Rate limited by the Claude API. Try again shortly."})
        except Exception as exc:  # noqa: BLE001 - surface a readable message to the UI
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})
        else:
            self._send(200, {"reply": reply})

    def log_message(self, fmt, *args):  # quieter console output
        return
