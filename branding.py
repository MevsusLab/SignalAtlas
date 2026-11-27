from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QImage, QTextCursor, QTextDocument, QTextImageFormat


APP_NAME = 'SignalAtlas'
ASSETS = Path(__file__).resolve().parent / 'assets'
LOGO_FILE = ASSETS / 'signalatlas-logo.png'
ICON_FILE = ASSETS / 'signalatlas.ico'


def add_report_logo(document):
    logo = QImage(str(LOGO_FILE))
    if logo.isNull():
        return

    resource = 'signalatlas-logo.png'
    document.addResource(QTextDocument.ResourceType.ImageResource, QUrl(resource), logo)
    image_format = QTextImageFormat()
    image_format.setName(resource)
    image_format.setWidth(144)
    image_format.setHeight(144 * logo.height() / logo.width())

    cursor = QTextCursor(document)
    cursor.insertImage(image_format)
    cursor.insertBlock()
