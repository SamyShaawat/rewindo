"""Made-up bank messages. Wording and spacing match real ones."""
from decimal import Decimal

SAMPLES = [
    {
        'bank': 'NBE',
        'text': 'تم إضافة تحويل لحظي لحسابكم رقم 0042 بمبلغ 1250.00 جم من منى سمير عبد الرحمن حسن رقم مرجعي 100000000001 يوم 10-01 الساعة 15:16 للمزيد اتصل بـ 19623',
        'direction': 'in',
        'amount': Decimal('1250.00'),
        'account': '0042',
        'sender': 'منى سمير عبد الرحمن حسن',
        'reference': '100000000001',
    },
    {
        'bank': 'NBE',
        'text': 'تم تنفيذ تحويل لحظي من حسابكم رقم 0042 بمبلغ 1250.00 جم إلى MONA S***** A*** H***** رقم مرجعي 100000000002 يوم 10-02 الساعة 09:05 للمزيد اتصل بـ 19623',
        'direction': 'out',
        'amount': Decimal('1250.00'),
        'account': '0042',
        'sender': 'MONA S***** A*** H*****',
        'reference': '100000000002',
    },
    {
        'bank': 'CIB',
        'text': 'يرجى العلم انه تم تنفيذ تحويل لحظي بمبلغ 1250.00 جم إلى حسابك المنتهي بـ ********0042 من MONA SAMIR برقم مرجعي a1b2c3d4 بتاريخ 02-10-2026 17:34 للمزيد، برجاء الاتصال بـ 19666',
        'direction': 'in',
        'amount': Decimal('1250.00'),
        'account': '0042',
        'sender': 'MONA SAMIR',
        'reference': 'a1b2c3d4',
    },
    {
        'bank': 'CIB',
        'text': 'يرجى العلم انه تم تنفيذ تحويل لحظي بمبلغ 1250.00 جم من حسابك المنتهي بـ ********0042 برقم مرجعي d4c3b2a1 بتاريخ 02-10-2026 17:03 للمزيد، برجاء الاتصال بـ 19666',
        'direction': 'out',
        'amount': Decimal('1250.00'),
        'account': '0042',
        'sender': None,
        'reference': 'd4c3b2a1',
    },
    {
        'bank': 'CIB',
        'text': 'رمز التحقق لمرة واحدة هو 481516. لا تشاركه مع أي شخص.',
        'direction': 'other',
        'amount': None,
        'account': None,
        'sender': None,
        'reference': None,
    },
]
