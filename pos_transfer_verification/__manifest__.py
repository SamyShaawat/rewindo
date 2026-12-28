{
    'name': 'Weslet',
    'version': '19.0.0.1.0',  # PORT: series prefix per branch.
    'category': 'Sales/Point of Sale',
    'summary': 'Match Point of Sale orders to bank transfer alerts',
    'author': 'Samy Mostafa Shaawat',
    'license': 'LGPL-3',
    'depends': ['point_of_sale'],
    'data': [
        'security/groups.xml',
        # PORT: 20.0 has one ir.access.csv for both of these.
        'security/ir.model.access.csv',
        'security/rules.xml',
        'data/bank_formats.xml',
        'views/bank_format_views.xml',
        'views/transfer_account_views.xml',
        'views/pos_payment_method_views.xml',
    ],
}
