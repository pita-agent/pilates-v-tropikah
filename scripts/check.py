"""Dependency-free structural and JavaScript syntax checks."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'index.html').read_text(encoding='utf-8')


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.feed(HTML)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.elements = Document().elements

    def test_russian_and_responsive(self):
        self.assertIn(('html', {'lang': 'ru'}), self.elements)
        self.assertTrue(any(tag == 'meta' and a.get('name') == 'viewport' for tag, a in self.elements))
        self.assertEqual(sum(tag == 'h1' for tag, _ in self.elements), 1)

    def test_unique_ids_and_valid_anchors(self):
        ids = [a['id'] for _, a in self.elements if 'id' in a]
        self.assertEqual(len(ids), len(set(ids)))
        for tag, attrs in self.elements:
            href = attrs.get('href', '')
            if tag == 'a' and href.startswith('#') and href != '#':
                self.assertIn(href[1:], ids)

    def test_no_remote_dependencies(self):
        for tag, attrs in self.elements:
            if tag in ('script', 'img', 'iframe', 'link'):
                for attr in ('src', 'href'):
                    self.assertFalse(attrs.get(attr, '').startswith(('http:', 'https:', '//')))
        self.assertNotRegex(HTML, r'@import\s|url\([\"\']?https?://')

    def test_form_is_explicit_demo(self):
        self.assertIn('event.preventDefault()', HTML)
        self.assertIn('заявка не отправлена', HTML)
        self.assertIn('Платежи не принимаются', HTML)
        self.assertNotRegex(HTML, r'\bfetch\(|XMLHttpRequest|localStorage|sessionStorage')

    def test_confirmed_training_information(self):
        for text in ('55 минут', 'Для любого уровня подготовки', '7 человек', '2\u00a0000 ₽', 'Сотова Ирина', 'Опыт с 2010 года', 'Сертифицированный тренер Polestar Pilates'):
            self.assertIn(text, HTML)
        for text in ('[Укажите длительность занятия]', '[Укажите необходимый уровень подготовки]', '[Укажите количество участников]', '[Сумма и валюта]', '[Имя преподавателя]'):
            self.assertNotIn(text, HTML)

    def test_supplied_greenhouse_photos(self):
        images = [attrs for tag, attrs in self.elements if tag == 'img' and attrs.get('src', '').startswith('assets/greenhouse-')]
        self.assertEqual(len(images), 4)
        for attrs in images:
            self.assertTrue(attrs.get('alt'))
            path = ROOT / attrs['src']
            self.assertTrue(path.is_file(), str(path))
            self.assertLess(path.stat().st_size, 700_000)
        self.assertNotIn('Здесь будет<br>ваша оранжерея', HTML)

    def test_organizer_story_and_meeting_place(self):
        for text in ('По первому образованию я биолог', 'природу и движение в удовольствие', 'душевными и согревающими', 'Оранжерейный комплекс ботанического сада УрО РАН', 'Екатеринбург, ул. 8 Марта, 202а', 'Вход, маршрут и место сбора уточняются'):
            self.assertIn(text, HTML, msg=f'Отсутствует: {text}')
        self.assertNotIn('[Несколько личных слов', HTML)
        self.assertNotIn('[Название ботанического сада]', HTML)
        self.assertNotIn('[Город, улица, номер дома]', HTML)

    def test_instructor_photos(self):
        images = [attrs for tag, attrs in self.elements if tag == 'img' and attrs.get('src', '').startswith('assets/irina-')]
        self.assertEqual([attrs['src'] for attrs in images], ['assets/irina-main.webp'])
        self.assertIn('class="host-photo instructor-photo"', HTML)
        self.assertNotIn('Место для фотографии преподавателя', HTML)
        self.assertNotIn('host-gallery', HTML)
        for removed in ('irina-portrait.webp', 'irina-practice.webp'):
            self.assertNotIn(removed, HTML)
            self.assertFalse((ROOT / 'assets' / removed).exists())
        for attrs in images:
            self.assertTrue(attrs.get('alt'))
            path = ROOT / attrs['src']
            self.assertTrue(path.is_file(), str(path))
            self.assertLess(path.stat().st_size, 700_000)

    def test_javascript_syntax(self):
        scripts = re.findall(r'<script>(.*?)</script>', HTML, re.S)
        self.assertTrue(scripts)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'site.js'
            path.write_text('\n'.join(scripts), encoding='utf-8')
            result = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
