from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def make_pdf(project, data):
    stream = BytesIO()
    styles = getSampleStyleSheet()
    story = []
    def add(text, style='BodyText'):
        story.append(Paragraph(escape(str(text)).replace('\n', '<br/>'), styles[style]))
        story.append(Spacer(1, 6))
    add('BriefReady', 'Heading3')
    add(project.project_title, 'Title')
    add('Client: ' + (project.client_name or 'Not provided'))
    add('Original request', 'Heading2')
    add(project.original_request)
    add('Summary', 'Heading2')
    add(data['summary'])
    for status in ('Confirmed', 'Unclear', 'Missing'):
        add(status, 'Heading2')
        for r in data['requirements']:
            if r['status'] == status:
                add(r['text'])
                if r['quote']:
                    add('Source: ' + r['quote'])
    add('Deliverables', 'Heading2')
    for d in data['deliverables']:
        add(('[x] ' if d['completed'] else '[ ] ') + d['name'])
    add('Client questions', 'Heading2')
    for q in data['questions']:
        add(q['text'] + (' — ' + q['answer'] if q['answer'] else ''))
    SimpleDocTemplate(stream, title=project.project_title).build(story)
    stream.seek(0)
    return stream

