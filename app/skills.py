"""Skill dictionary: name -> (regex, where to learn it).

Patterns are case-insensitive unless they start with (?-i:...), which is used
for names that are also ordinary English words (Excel, Swift).
"""
import re

_RAW = {
    "Python": (r"python", "https://docs.python.org/3/tutorial/"),
    "Java": (r"java(?!\s*script)", "https://dev.java/learn/"),
    "JavaScript": (r"javascript|java script|\bes6\b", "https://developer.mozilla.org/en-US/docs/Web/JavaScript"),
    "TypeScript": (r"typescript", "https://www.typescriptlang.org/docs/"),
    "C++": (r"c\+\+|\bcpp\b", "https://en.cppreference.com/"),
    "C#": (r"c#|c sharp", "https://learn.microsoft.com/en-us/dotnet/csharp/"),
    ".NET": (r"\.net\b|dotnet|asp\.net", "https://learn.microsoft.com/en-us/dotnet/"),
    "PHP": (r"php", "https://www.php.net/manual/en/"),
    "Go": (r"golang|(?-i:Go)(?=\s*(?:,|/|\bor\b|\band\b|developer|engineer|language))", "https://go.dev/learn/"),
    "Kotlin": (r"kotlin", "https://kotlinlang.org/docs/home.html"),
    "Swift": (r"(?-i:Swift)|swiftui", "https://www.swift.org/documentation/"),
    "Dart": (r"(?-i:Dart)", "https://dart.dev/guides"),
    "Flutter": (r"flutter", "https://docs.flutter.dev/"),
    "React Native": (r"react[\s-]native", "https://reactnative.dev/docs/getting-started"),
    "Android": (r"android", "https://developer.android.com/courses"),
    "HTML": (r"html5?", "https://developer.mozilla.org/en-US/docs/Web/HTML"),
    "CSS": (r"css3?", "https://developer.mozilla.org/en-US/docs/Web/CSS"),
    "Tailwind CSS": (r"tailwind(?:\s?css)?", "https://tailwindcss.com/docs"),
    "Bootstrap": (r"bootstrap", "https://getbootstrap.com/docs/"),
    "React": (r"(?<!to )(?<!can )react(?:\.?js)?(?![\s-]native|\s+(?:to|quickly|fast|on|when|appropriately)\b)", "https://react.dev/learn"),
    "Next.js": (r"next\.?js", "https://nextjs.org/learn"),
    "Vue": (r"vue(?:\.?js)?", "https://vuejs.org/guide/"),
    "Angular": (r"angular(?:js)?", "https://angular.dev/"),
    "Node.js": (r"node(?:\.?js)", "https://nodejs.org/en/learn"),
    "Express": (r"express\.?js|(?-i:Express)", "https://expressjs.com/"),
    "FastAPI": (r"fast\s?api", "https://fastapi.tiangolo.com/tutorial/"),
    "Django": (r"django", "https://docs.djangoproject.com/"),
    "Flask": (r"flask", "https://flask.palletsprojects.com/"),
    "Laravel": (r"laravel", "https://laravel.com/docs"),
    "Spring Boot": (r"spring[\s-]?boot", "https://spring.io/guides"),
    "WordPress": (r"wordpress", "https://learn.wordpress.org/"),
    "REST APIs": (r"rest(?:ful)?[\s-]?(?:apis?|services?|endpoints?)|restful", "https://restfulapi.net/"),
    "GraphQL": (r"graphql", "https://graphql.org/learn/"),
    "SQL": (r"sql", "https://sqlbolt.com/"),
    "MySQL": (r"mysql", "https://dev.mysql.com/doc/"),
    "PostgreSQL": (r"postgres(?:ql)?", "https://www.postgresql.org/docs/current/tutorial.html"),
    "MongoDB": (r"mongo\s?db", "https://www.mongodb.com/docs/"),
    "Firebase": (r"firebase", "https://firebase.google.com/docs"),
    "Redis": (r"redis", "https://redis.io/docs/"),
    "Git": (r"git(?:hub|lab)?", "https://git-scm.com/book"),
    "Docker": (r"docker", "https://docs.docker.com/get-started/"),
    "Kubernetes": (r"kubernetes|k8s", "https://kubernetes.io/docs/tutorials/"),
    "AWS": (r"aws|amazon web services", "https://docs.aws.amazon.com/"),
    "Azure": (r"azure", "https://learn.microsoft.com/en-us/training/azure/"),
    "Google Cloud": (r"gcp|google cloud", "https://cloud.google.com/docs"),
    "CI/CD": (r"ci\s?/\s?cd|github actions|jenkins", "https://docs.github.com/en/actions"),
    "Terraform": (r"terraform", "https://developer.hashicorp.com/terraform/tutorials"),
    "Linux": (r"linux|ubuntu", "https://linuxjourney.com/"),
    "Machine Learning": (r"machine learning|scikit[\s-]?learn|sklearn", "https://scikit-learn.org/stable/getting_started.html"),
    "Deep Learning": (r"deep learning|neural networks?", "https://www.deeplearningbook.org/"),
    "TensorFlow": (r"tensorflow|keras", "https://www.tensorflow.org/tutorials"),
    "PyTorch": (r"pytorch", "https://pytorch.org/tutorials/"),
    "NLP": (r"nlp|natural language processing", "https://huggingface.co/learn"),
    "LLMs": (r"llms?|large language models?|generative ai|gen\s?ai|langchain", "https://huggingface.co/learn"),
    "MCP": (r"mcp|model context protocol", "https://modelcontextprotocol.io/"),
    "Computer Vision": (r"computer vision|opencv", "https://docs.opencv.org/"),
    "Pandas": (r"pandas", "https://pandas.pydata.org/docs/getting_started/"),
    "NumPy": (r"numpy", "https://numpy.org/learn/"),
    "Data Analysis": (r"data analy(?:sis|tics)", "https://www.kaggle.com/learn"),
    "Power BI": (r"power\s?bi", "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"),
    "Tableau": (r"tableau", "https://www.tableau.com/learn/training"),
    "Excel": (r"(?-i:Excel)|ms excel|microsoft excel", "https://support.microsoft.com/excel"),
    "Testing": (r"unit test(?:s|ing)?|pytest|jest|selenium|cypress|test automation|quality assurance", "https://docs.pytest.org/"),
    "Figma": (r"figma", "https://help.figma.com/"),
    "UI/UX Design": (r"ui\s?/\s?ux|ux design|user research|wireframes?|wireframing", "https://help.figma.com/"),
    "SEO": (r"seo|search engine optimi[sz]ation", "https://developers.google.com/search/docs"),
    "Google Ads": (r"google ads|adwords|ppc", "https://skillshop.withgoogle.com/"),
    "Social Media": (r"social media", "https://skillshop.withgoogle.com/"),
    "Content Writing": (r"content writing|copywriting|copywriter", "https://developers.google.com/tech-writing"),
    "Video Editing": (r"video editing|premiere pro|davinci resolve|after effects", "https://www.blackmagicdesign.com/products/davinciresolve/training"),
    "Cybersecurity": (r"cyber\s?security|information security|penetration testing|owasp", "https://owasp.org/www-project-top-ten/"),
    "Agile": (r"agile|scrum|jira", "https://scrumguides.org/"),
    "Project Management": (r"project management", "https://scrumguides.org/"),
    "Communication": (r"communication skills?|strong communicat\w+|presentation skills?", ""),
    "Teamwork": (r"team\s?work|team player|collaborat\w+", ""),
}

PATTERNS = {
    name: re.compile(rf"(?<![\w+#])(?:{pattern})(?![\w+#])", re.IGNORECASE)
    for name, (pattern, _) in _RAW.items()
}
RESOURCES = {name: url for name, (_, url) in _RAW.items()}

# Knowing the key counts as knowing the values too.
IMPLIES = {
    "MySQL": ["SQL"], "PostgreSQL": ["SQL"], "Next.js": ["React", "JavaScript"],
    "React": ["JavaScript"], "Vue": ["JavaScript"], "Node.js": ["JavaScript"],
    "Express": ["Node.js", "JavaScript"], "TypeScript": ["JavaScript"],
    "FastAPI": ["Python", "REST APIs"], "Django": ["Python"], "Flask": ["Python"],
    "Laravel": ["PHP"], "Flutter": ["Dart"], "Spring Boot": ["Java"],
    "TensorFlow": ["Deep Learning"], "PyTorch": ["Deep Learning"],
}


def find_skills(text: str) -> list[str]:
    """Skills literally named in the text."""
    return [name for name, rx in PATTERNS.items() if rx.search(text)]


def expand(skills: list[str]) -> set[str]:
    """Add the skills that the listed ones imply."""
    known = set(skills)
    for skill in skills:
        known.update(IMPLIES.get(skill, []))
    return known


_NICE = re.compile(r"nice[\s-]to[\s-]have|preferred|bonus|(?:is|are|be) a plus|\bplus\b|good to have|optional|desirable", re.I)
_MUST = re.compile(r"must[\s-]have|require(?:d|ments)|responsibilit|what you.ll|qualifications|about", re.I)


def split_job_skills(text: str) -> tuple[list[str], list[str]]:
    """Return (required, nice_to_have) skills of a job advert.

    A heading such as "Nice to have:" applies to the lines after it, until the
    next heading. In a normal sentence it applies to that sentence only.
    """
    required, nice = set(), set()
    in_nice = False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        is_heading = len(line) < 60 and (line.endswith(":") or len(line.split()) <= 5)
        if is_heading and _NICE.search(line):
            in_nice = True
        elif is_heading and _MUST.search(line):
            in_nice = False
        for sentence in re.split(r"(?<=[.;])\s+", line):
            target = nice if in_nice or _NICE.search(sentence) else required
            target.update(find_skills(sentence))
    order = list(PATTERNS)
    return sorted(required, key=order.index), sorted(nice - required, key=order.index)


def alternatives(text: str) -> list[set[str]]:
    """Pairs joined by "or", such as "FastAPI or Django": knowing one is enough."""
    spans = sorted((m.start(), m.end(), name) for name, rx in PATTERNS.items() for m in rx.finditer(text))
    return [
        {a[2], b[2]} for a, b in zip(spans, spans[1:])
        if a[2] != b[2] and re.fullmatch(r"\s*,?\s*or\s+", text[a[1]:b[0]], re.I)
    ]
