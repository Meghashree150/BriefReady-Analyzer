"""Deterministic, source-linked requirement analysis."""
import re

VAGUE = {
    'modern': 'The preferred visual style is unspecified.',
    'user-friendly': 'The intended users and usability criteria need definition.',
    'fast': 'A measurable performance target is needed.',
    'attractive': 'Visual preferences need examples.',
    'advanced': 'The intended capabilities need detail.',
    'secure': 'Security controls and access rules need definition.',
    'easy to use': 'Usability expectations need measurable criteria.',
    'quickly': 'The exact delivery date is unknown.',
    'asap': 'The exact delivery date is unknown.',
    'simple': 'The expected level of simplicity needs clarification.',
    'soon': 'The exact delivery date is unknown.',
    'user friendly': 'Usability expectations need clarification.',
}
DELIVERABLE = re.compile(r'\b(website|web app(?:lication)?|mobile app(?:lication)?|app|dashboard|portal|system|report|document|prototype)\b', re.I)
SLOTS = [
    ('Pages', r'\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+pages?\b|\bpages?\s+(?:include|are|called|:)', 'How many pages are required, and which pages should be included?'),
    ('Features', r'\b(login|log in|booking|payment|search|attendance|notifications?|catalogue|catalog|menu|cart|checkout|registration|features?\s*:|features?\s+include)\b', 'Which features are essential for the first version?'),
    ('Audience', r'\b(for (students|customers|patients|teachers|employees|doctors|children|adults|staff|users|parents)|target (audience|users)|used by|audience\s*:)\b', 'Who is the target audience?'),
    ('Content', r'\b(content (provided|by|from)|(?:we|client|team|I|they) (?:will |shall )?(?:provide|supply|write|supply the) (?:the )?(?:content|text|images)|content owner)\b', 'Who will provide the text and images?'),
    ('Design', r'\b(blue|purple|green|figma|brand guidelines|design reference|design style|wireframe)\b', 'Do you have preferred design references or brand guidelines?'),
    ('Technical', r'\b(android|ios|react|flask|python|wordpress|responsive|postgresql|html|javascript|platform|technology)\b', 'Are there required platforms or technologies?'),
    ('Deadline', r'\b(?:by|before|deadline(?: is|:)?|due(?: on)?)\s+(?:\d|january|february|march|april|may|june|july|august|september|october|november|december|monday|tuesday|wednesday|thursday|friday|saturday|sunday)', 'What is the expected delivery date?'),
    ('Budget', r'(?:[$₹£€]\s*\d|\b(?:budget|cost)\s*(?:is|:|of)?\s*\d|\b\d+\s*(?:usd|inr|rupees|dollars))', 'What budget range should the team plan for?'),
    ('Completion', r'\b(acceptance criteria|definition of done|complete when|done when|acceptance test|completion criteria)\b', 'How will the client verify that the work is complete?'),
]


def analyze(original):
    entries = []
    seen = set()
    def add(text, kind, status, quote):
        key = (text.casefold(), status)
        if key not in seen:
            seen.add(key)
            entries.append(dict(text=text, kind=kind, status=status, quote=quote))
    # Split on sentence endings while preserving exact source text.
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', original) if s.strip()]
    vague_pattern = re.compile(r'\b(' + '|'.join(re.escape(k) for k in sorted(VAGUE, key=len, reverse=True)) + r')\b', re.I)
    for sentence in sentences[:35]:
        vague = list(vague_pattern.finditer(sentence))
        match = DELIVERABLE.search(sentence)
        if match:
            add('Develop the ' + match.group(0).lower() + ' requested by the client.',
                'Deliverable', 'Confirmed', sentence[:1200])
        elif not vague and re.search(r'\b(need|must|should|require|include|will|by|provide|only)\b', sentence, re.I):
            add(sentence[:1200], 'Requirement', 'Confirmed', sentence[:1200])
        for term in vague:
            word = term.group(0).lower()
            add(word.capitalize() + ': ' + VAGUE[word], 'Ambiguity', 'Unclear', term.group(0))
    questions = []
    for label, pattern, question in SLOTS:
        present = re.search(pattern, original, re.I)
        if present:
            continue
        # Website-specific decisions apply only to website requests.
        if label in ('Pages', 'Content') and not re.search(r'\b(website|web site|webpage|site)\b', original, re.I):
            continue
        if label == 'Budget' and not re.search(r'\b(budget|cost|price|pricing|paid|payment)\b|[$₹£€]', original, re.I):
            continue
        add(label + ' — to be confirmed', label, 'Missing', '')
        questions.append(question)
    if any(e['status'] == 'Unclear' and e['text'].startswith(('Modern:', 'Attractive:', 'Simple:')) for e in entries):
        questions.insert(0, 'Can you share examples of the preferred design style?')
    if any(e['status'] == 'Unclear' and e['text'].startswith(('Quickly:', 'Asap:', 'Soon:')) for e in entries):
        questions.insert(0, 'What is the exact delivery deadline?')
    questions = list(dict.fromkeys(questions))
    deliverables = [dict(name=e['text'], description='Based on the client request', completed=False)
                    for e in entries if e['status'] == 'Confirmed' and e['kind'] == 'Deliverable']
    return dict(summary=original[:1200], requirements=entries[:80],
                questions=[dict(text=q, answer='', status='Pending') for q in questions[:15]],
                deliverables=deliverables)


def validate_content(data, original):
    if not isinstance(data, dict) or not isinstance(data.get('summary'), str) or not data['summary'].strip():
        raise ValueError('A project summary is required.')
    if len(data['summary']) > 3000:
        raise ValueError('Summary is too long.')
    for key in ('requirements', 'questions', 'deliverables'):
        if not isinstance(data.get(key), list) or len(data[key]) > 100:
            raise ValueError('Too many entries or invalid data.')
    for row in data['requirements']:
        if not isinstance(row, dict) or not isinstance(row.get('text'), str) or not row['text'].strip():
            raise ValueError('Invalid requirement entry.')
        if not isinstance(row.get('quote', ''), str):
            raise ValueError('Invalid source quote.')
        if row.get('status') not in ('Confirmed', 'Unclear', 'Missing'):
            raise ValueError('Invalid requirement status.')
        if row.get('kind') not in ('Deliverable', 'Feature', 'Constraint', 'Date', 'Responsibility', 'Requirement', 'Ambiguity', 'Pages', 'Features', 'Audience', 'Content', 'Design', 'Technical', 'Deadline', 'Budget', 'Completion'):
            raise ValueError('Invalid requirement category.')
        if row['status'] != 'Missing' and (not row.get('quote') or row['quote'] not in original):
            raise ValueError('Confirmed and unclear entries need an exact source quote.')
    for group in ('requirements', 'questions', 'deliverables'):
        for row in data[group]:
            if not isinstance(row, dict) or any(isinstance(v, str) and len(v) > 3000 for v in row.values()):
                raise ValueError('An entry is too long or invalid.')
            field = {'requirements': 'text', 'questions': 'text', 'deliverables': 'name'}[group]
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError('Every entry needs text.')
            if group == 'questions' and not isinstance(row.get('answer', ''), str):
                raise ValueError('Invalid answer.')
            if group == 'deliverables' and (not isinstance(row.get('description', ''), str)
                                            or not isinstance(row.get('completed', False), bool)):
                raise ValueError('Invalid deliverable.')
    return data

