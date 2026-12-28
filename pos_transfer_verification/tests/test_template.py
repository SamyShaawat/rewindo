import logging
import time
from decimal import Decimal

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools.convert import convert_file

from ..models.template import check_template, normalize, parse
from .samples import SAMPLES

_logger = logging.getLogger(__name__)

MODULE = 'pos_transfer_verification'
BANKS = ('CIB', 'NBE')
TAUGHT = '{amount} {account} {sender} {reference} {when}'


@tagged('post_install', '-at_install')
class TestTemplate(TransactionCase):

    def _format(self, bank):
        return self.env.ref(f'{MODULE}.bank_format_{bank.lower()}')

    def _received(self, bank):
        return next(s for s in SAMPLES
                    if s['bank'] == bank and s['direction'] == 'in')

    def test_samples(self):
        for sample in SAMPLES:
            for bank in BANKS:
                with self.subTest(sample=sample['text'], format=bank):
                    result = parse(self._format(bank).template, sample['text'])
                    if sample['direction'] != 'in' or sample['bank'] != bank:
                        self.assertIsNone(result)
                        continue
                    for key in ('amount', 'account', 'sender', 'reference'):
                        self.assertEqual(result[key], sample[key], key)
                    self.assertIn(result['when'], sample['text'])

    def test_builtin_records(self):
        for bank, senders in (('CIB', 'CIB'), ('NBE', 'BanK-AlAhly')):
            bank_format = self._format(bank)
            self.assertTrue(bank_format.builtin)
            self.assertTrue(bank_format.auto_allowed)
            self.assertTrue(bank_format.has_reference)
            self.assertFalse(bank_format.company_id)
            self.assertEqual(bank_format.sender_ids, senders)

    def test_negated(self):
        for bank in BANKS:
            text = 'لم يتم ' + self._received(bank)['text']
            self.assertIsNone(parse(self._format(bank).template, text))

    def test_same_result_with_marks_and_arabic_digits(self):
        arabic = {ord(str(n)): chr(0x0660 + n) for n in range(10)}
        arabic[ord('.')] = '\u066b'
        for bank in BANKS:
            template = self._format(bank).template
            sample = self._received(bank)
            text = sample['text'].replace('1250.00', '1234.00'.translate(arabic))
            text = text.replace(' ', ' \u200f\u061c ')
            result = parse(template, text)
            self.assertEqual(result['amount'], Decimal('1234.00'))
            self.assertEqual(result['reference'], sample['reference'])
        self.assertEqual(normalize(' إِضَافـة\u200f  أ آ ۱٬۲ '), 'اضافة ا ا 1,2')

    def test_ambiguous_amount(self):
        template = 'paid {amount} to {account}'
        for text, amount in (('1,234.00', '1234.00'), ('1,234,567.5', '1234567.5'),
                             ('5', '5')):
            self.assertEqual(
                parse(template, f'paid {text} to 0042')['amount'], Decimal(amount))
        for text in ('1.234,00', '12 34', '12,34', '1.234', '0.00', '9' * 10):
            self.assertIsNone(parse(template, f'paid {text} to 0042'), text)
        # Nothing may follow that would make the value part of a longer one.
        for text in ('paid 12.5.1', 'paid 1,234,5'):
            self.assertIsNone(parse('{account} paid {amount}', f'0042 {text}'), text)

    def test_fake_reference_in_sender(self):
        for bank in BANKS:
            template = self._format(bank).template
            sample = self._received(bank)
            fake = 'MONA رقم مرجعي 999 يوم 1 برقم مرجعي 999 بتاريخ 1'
            result = parse(template, sample['text'].replace(sample['sender'], fake))
            if result:
                self.assertEqual(result['reference'], sample['reference'])
        # Short enough for both readings to fit: refused.
        self.assertIsNone(parse(
            '{amount} {account} from {sender} ref {reference} on {when} end',
            '5 0042 from A ref 999 on B ref 111 on C end'))
        # A true name over the limit must not leave the fake as the only reading.
        self.assertIsNone(parse(
            '{amount} {account} from {sender} ref {reference} on {when} end',
            f'5 0042 from {"A" * 70} ref 999 on B ref 111 on C end'))
        self.assertIsNone(parse(
            'from {sender} paid {amount} to {account} on {when} end',
            f'from {"A" * 70} paid 9999 to 0042 on B paid 5 to 0042 on C end'))
        for bank in BANKS:
            template = self._format(bank).template
            sample = self._received(bank)
            for fake in (' رقم مرجعي 999 يوم 1', ' برقم مرجعي 999 بتاريخ 1'):
                for length in range(121):
                    result = parse(template, sample['text'].replace(
                        sample['sender'], 'A' * length + fake))
                    if result:
                        for key in ('amount', 'reference'):
                            self.assertEqual(result[key], sample[key], (bank, length))

    def test_check_template(self):
        check_template(TAUGHT)
        for template in (
            '{amount}', '{account}', '{amount} {amount} {account}',
            '{amount} {account} {account}', '{amount} {account} {sender} {sender}',
            '{amount} {account} {reference} {reference}',
            '{amount} {account} {when} {when}', '{amount} {account} {bank}',
            '{amount} {account} {', '{amount} {account} }', '{amount}{account}',
            '{amount}\u200f{account}', '{amount} {account}' + 'x' * 1000,
        ):
            with self.subTest(template=template), self.assertRaises(ValueError):
                check_template(template)

    def test_invalid_template_on_a_format(self):
        formats = self.env['pos.transfer.bank.format']
        with self.assertRaises(ValidationError):
            formats.create({'name': 'x', 'template': '{amount}'})
        bank_format = formats.create({'name': 'x', 'template': TAUGHT})
        with self.assertRaises(ValidationError):
            bank_format.template = '{amount}{account}'

    def test_long_text(self):
        template = '{amount} {account}'
        self.assertTrue(parse(template, '5 0042'))
        self.assertIsNone(parse(template, '5 0042' + ' ' * 995))

    def test_hostile_text_is_fast(self):
        templates = [self._format(bank).template for bank in BANKS] + [TAUGHT]
        slowest = 0
        for template in templates:
            # A right beginning, so that matching gets as far as the sender.
            start = template.split('{sender}')[0].replace(
                '{amount}', '5').replace('{account}', '0042')
            for unit in (
                'a ', '1 ', '1,000', '*', 'رقم مرجعي a1 يوم ',
                'برقم مرجعي a1 بتاريخ ',
            ):
                for prefix in ('', start):
                    text = (prefix + unit * 1000)[:1000]
                    begin = time.perf_counter()
                    parse(template, text)
                    elapsed = time.perf_counter() - begin
                    slowest = max(slowest, elapsed)
                    self.assertLess(elapsed, 0.1, (template, unit))
        # Only messages that match reach the second pattern: take the longest ones.
        values = {
            '{amount}': '999,999,999.99', '{account}': '*' * 30 + '1' * 30,
            '{sender}': 'a' * 80, '{reference}': 'r' * 40, '{when}': 'b' * 40,
        }
        for template in templates + [
            '{sender} {amount} {account} {when} ' + 'a ' * 350,
        ]:
            text = template
            for placeholder, value in values.items():
                text = text.replace(placeholder, value)
            begin = time.perf_counter()
            result = parse(template, text)
            elapsed = time.perf_counter() - begin
            slowest = max(slowest, elapsed)
            self.assertTrue(result, template)
            self.assertLess(elapsed, 0.1, template)
        _logger.info("Slowest hostile message: %.4f s", slowest)

    def test_builtin_formats_keep_automatic_after_upgrade(self):
        for bank in BANKS:
            bank_format = self._format(bank)
            template = bank_format.template
            bank_format.sudo().template = '{amount} {account}'
            self.assertFalse(bank_format.auto_allowed)
            convert_file(self.env, MODULE, 'data/bank_formats.xml', {}, mode='update')
            self.assertEqual(bank_format.template, template)
            self.assertTrue(bank_format.auto_allowed)
