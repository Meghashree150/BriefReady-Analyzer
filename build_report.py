"""Generate the Round 2 report. Set PUBLIC_URL after deployment."""
import os
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'docs' / 'BriefReady_Round2_Report.pdf'
OUT.parent.mkdir(exist_ok=True)
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='BRBody', parent=styles['BodyText'], fontSize=11, leading=16,
                          textColor=colors.HexColor('#202944'), spaceAfter=10))


def p(text, style='BRBody'):
    return Paragraph(escape(text), styles[style])


story = [
    p('ROUND 2 / FUNCTIONAL PRODUCT DEVELOPMENT', 'Heading3'),
    p('BriefReady', 'Title'),
    p('AI-Powered Project Requirement Analyzer', 'Heading2'),
    p('Problem', 'Heading2'),
    p('Freelancers and small teams receive incomplete project requests. Missing decisions about scope, deadlines and responsibilities can lead to conflicting expectations.'),
    p('Solution', 'Heading2'),
    p('BriefReady turns a pasted request into an editable brief. It separates confirmed requirements, unclear wording and missing decisions. Source phrases remain visible for review.'),
    p('Working features', 'Heading2'),
    p('Account registration and login, private project dashboard, source-linked analysis, editable questions, deliverables checklist, saved project history, clipboard copy and PDF export.'),
    PageBreak(),
    p('Implementation', 'Title'),
    p('Architecture', 'Heading2'),
    p('The responsive Bootstrap interface submits requests to Flask blueprints. A Python rule-based analysis engine identifies explicit language and potential gaps. SQLAlchemy stores project records in PostgreSQL on deployment. Flask-Migrate manages schema changes.'),
    p('Source traceability', 'Heading2'),
    p('Confirmed and unclear entries retain exact phrases from the original request. The server validates these quotes before saving. Users can correct the analysis and mark deliverables complete.'),
    p('Example', 'Heading2'),
    p('Request: Build a modern website quickly.'),
    p('The engine identifies the website deliverable, flags modern and quickly for clarification, and asks about pages, features, content and the delivery date. Results require human review.'),
    p('Security', 'Heading2'),
    p('Passwords are hashed, forms use CSRF tokens, and project queries enforce user ownership. Secrets are supplied through environment variables.'),
    PageBreak(),
    p('Verification and submission', 'Title'),
    p('Local verification', 'Heading2'),
    p('Four automated tests passed using temporary SQLite databases. Coverage includes authentication, analysis, project creation, editing, deletion, PDF export, validation and user isolation. PostgreSQL deployment requires a separate smoke test.'),
    p('Deployment links', 'Heading2'),
    p('Website: ' + (os.getenv('PUBLIC_URL') or 'Add the verified Render URL after deployment.')),
    p('Repository: ' + (os.getenv('REPO_URL') or 'https://github.com/Meghashree150/BriefReady-Analyzer')),
    p('Demonstration', 'Heading2'),
    p('Register, create a brief using the example request, review and edit the results, save it, update a checklist item, copy questions and download the PDF.'),
    p('Add screenshots from the deployed application and verify both links before submitting.'),
]
SimpleDocTemplate(str(OUT), pagesize=(612, 792), leftMargin=50, rightMargin=50,
                  topMargin=48, bottomMargin=48, title='BriefReady Round 2 Report').build(story)
print(OUT)
