# Generated migration to clean supplier data before converting to ForeignKey

from django.db import migrations, models
import django.db.models.deletion


def clear_supplier_fields(apps, schema_editor):
    """Clear CharField data that will become ForeignKeys."""
    Supplier = apps.get_model('core', 'Supplier')
    # Clear the fields so they can be converted to FK
    Supplier.objects.all().update(payment_terms=None, currency=None)


def reverse_clear(apps, schema_editor):
    """Reverse operation - data is lost but that's expected."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_remove_receiptcapture_captured_by_and_more'),
    ]

    operations = [
        migrations.RunPython(clear_supplier_fields, reverse_clear),
        migrations.RemoveField(
            model_name='company',
            name='currency',
        ),
        migrations.RemoveField(
            model_name='supplier',
            name='payment_terms',
        ),
        migrations.RemoveField(
            model_name='supplier',
            name='currency',
        ),
        migrations.AddField(
            model_name='goodreceiving',
            name='supplier',
            field=models.ForeignKey(blank=True, editable=False, help_text='Auto-populated from PO', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='good_receivings', to='core.supplier'),
        ),
        migrations.AddField(
            model_name='unitofmeasure',
            name='base_unit',
            field=models.ForeignKey(blank=True, help_text="The smaller unit this converts to (e.g., BOX's base_unit is EA)", null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='derived_units', to='core.unitofmeasure'),
        ),
        migrations.AddField(
            model_name='unitofmeasure',
            name='conversion_factor',
            field=models.DecimalField(decimal_places=2, default='1', help_text='How many base_units in one of this unit (e.g., 6 for BOX if base_unit=EA)', max_digits=10),
        ),
        migrations.AddField(
            model_name='supplier',
            name='payment_terms',
            field=models.ForeignKey(blank=True, help_text='Payment terms for this supplier', null=True, on_delete=django.db.models.deletion.SET_NULL, to='core.paymentterm'),
        ),
        migrations.AddField(
            model_name='supplier',
            name='currency',
            field=models.ForeignKey(blank=True, help_text='Currency for orders from this supplier', null=True, on_delete=django.db.models.deletion.SET_NULL, to='core.currency'),
        ),
        migrations.AlterField(
            model_name='goodreceiving',
            name='company',
            field=models.ForeignKey(editable=False, on_delete=django.db.models.deletion.CASCADE, related_name='good_receivings', to='core.company'),
        ),
        migrations.AlterField(
            model_name='goodreceiving',
            name='job',
            field=models.ForeignKey(blank=True, editable=False, help_text='Auto-populated from PO if available', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='good_receivings', to='core.job'),
        ),
    ]
