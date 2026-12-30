"""Invented adverts, used only when the live jobs API cannot be reached."""


def _job(n, title, description):
    return {"job_id": f"sample_{n}", "title": title, "company": "Sample company (not a real job)",
            "location": "Remote", "url": None, "source": "sample", "description": description}


SAMPLE_JOBS = [
    _job(1, "Junior Python Backend Developer", "Requirements:\nPython, FastAPI or Django, REST APIs, PostgreSQL and Git.\nNice to have:\nDocker, Redis, AWS."),
    _job(2, "Frontend Developer (React)", "Requirements:\nReact, JavaScript, HTML, CSS and Git. Good communication skills.\nNice to have:\nTypeScript, Next.js, Tailwind CSS."),
    _job(3, "Machine Learning Intern", "Requirements:\nPython, machine learning, Pandas and NumPy.\nNice to have:\nPyTorch, NLP, LLMs, Docker."),
    _job(4, "Data Analyst", "Requirements:\nSQL, Excel, Power BI and data analysis. Presentation skills.\nNice to have:\nPython, Tableau."),
    _job(5, "Flutter Mobile Developer", "Requirements:\nFlutter, Dart, Firebase, REST APIs and Git.\nNice to have:\nKotlin, CI/CD."),
    _job(6, "DevOps Engineer", "Requirements:\nLinux, Docker, Kubernetes, AWS and CI/CD.\nNice to have:\nTerraform, Python."),
    _job(7, "QA Engineer", "Requirements:\nTest automation, Selenium, Agile and SQL.\nNice to have:\nPython, CI/CD."),
    _job(8, "Digital Marketing Executive", "Requirements:\nSEO, Google Ads, social media and content writing.\nNice to have:\nWordPress, data analytics."),
    _job(9, "UI/UX Designer", "Requirements:\nFigma, UI/UX design, wireframes and user research. Collaborates with developers.\nNice to have:\nHTML, CSS."),
    _job(10, "Full Stack Developer (MERN)", "Requirements:\nMongoDB, Express, React, Node.js, JavaScript and Git.\nNice to have:\nTypeScript, Docker, AWS."),
]
