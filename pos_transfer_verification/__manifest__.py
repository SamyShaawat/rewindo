{
    'name': 'Weslet',
    'version': '20.0.0.1.0',  # PORT: series prefix per branch.
    'category': 'Sales/Point of Sale',
    'summary': 'Match Point of Sale orders to bank transfer alerts',
    'author': 'Samy Mostafa Shaawat',
    'license': 'LGPL-3',
    'depends': ['point_of_sale'],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',  # PORT: ir.model.access.csv and ir.rule on 19.0/18.0.
        'data/bank_formats.xml',
        'views/bank_format_views.xml',
        'views/transfer_account_views.xml',
        'views/pos_payment_method_views.xml',
    ],
}
