"""Creates sample_scheme.pdf, a FICTIONAL scholarship scheme used for evaluation."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

PAGES = [
    ("Page 1: About the Scheme", [
        "The Sample Bright Future Scholarship is a fictional scheme created only for testing software.",
        "It supports students who are beginning an undergraduate degree.",
        "A total of 500 scholarships are offered each year. Half of them are reserved for girl students.",
        "The scholarship is paid for a maximum of three years.",
        "The scheme is managed by the Sample Education Office.",
    ]),
    ("Page 2: Who Can Apply", [
        "A student must be a resident of the state for at least five years.",
        "The minimum age is 17 years and the maximum age is 25 years on the date of application.",
        "The annual family income must be below 3 lakh rupees.",
        "Students whose family income is between 3 lakh and 4 lakh rupees may apply under the waiting list category.",
        "The student must have scored at least 60 percent marks in the higher secondary examination.",
        "Students with a disability certificate need only 50 percent marks.",
        "Students who already receive another state scholarship are not eligible.",
    ]),
    ("Page 3: Benefits", [
        "Each selected student receives 12000 rupees per year as tuition support.",
        "A one time book allowance of 2500 rupees is paid in the first year.",
        "Every selected student gets one laptop. A student who does not want a laptop receives 20000 rupees in cash instead.",
        "Hostel students receive an extra 800 rupees per month for ten months in a year.",
        "All payments are made directly to the student's bank account.",
    ]),
    ("Page 4: How to Apply", [
        "Applications are accepted only through the online portal.",
        "The student must upload an income certificate, a residence certificate, the higher secondary mark sheet and a passport size photo.",
        "Each uploaded file must be smaller than 2 MB.",
        "There is no application fee.",
        "The portal opens on 1 June and closes on 31 July each year.",
        "After submitting, the student should note down the application number.",
    ]),
    ("Page 5: Selection and Renewal", [
        "Students are ranked by higher secondary marks. If two students have equal marks, the one with the lower family income is ranked first.",
        "The selection list is published on 15 September.",
        "A student may file an appeal within 14 days of the list being published.",
        "To renew the scholarship, a student must keep at least 75 percent attendance and pass all subjects of the previous year.",
        "For questions, students can call the help desk on working days between 10 am and 5 pm.",
    ]),
]


def build(path: Path):
    styles = getSampleStyleSheet()
    story = []
    for number, (title, lines) in enumerate(PAGES):
        if number:
            story.append(PageBreak())
        story.append(Paragraph(title, styles["Heading1"]))
        story.extend(Paragraph(line, styles["BodyText"]) for line in lines)
    SimpleDocTemplate(str(path), pagesize=A4).build(story)


if __name__ == "__main__":
    target = Path(__file__).with_name("sample_scheme.pdf")
    build(target)
    print(f"Created {target}")
