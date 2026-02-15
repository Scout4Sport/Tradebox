(function() {
    'use strict';

    // Wait for Django admin to be ready
    document.addEventListener('DOMContentLoaded', function() {
        initGoodReceivingDynamicFiltering();
    });

    function initGoodReceivingDynamicFiltering() {
        const poSelect = document.getElementById('id_purchase_order');
        const receiptTypeSelect = document.getElementById('id_receipt_type');
        if (!poSelect) return; // Not on the GoodReceiving change form

        // Initial state
        updatePoLineOptions();
        updateReceiptTypeVisibility();

        // Listen for PO changes
        poSelect.addEventListener('change', function() {
            updatePoLineOptions();
        });

        // Listen for receipt type changes to show/hide PO sections
        if (receiptTypeSelect) {
            receiptTypeSelect.addEventListener('change', function() {
                updateReceiptTypeVisibility();
                updatePoLineOptions();
            });
        }
    }

    function updatePoLineOptions() {
        const poSelect = document.getElementById('id_purchase_order');
        const poId = poSelect ? poSelect.value : null;

        // Find all purchase_order_line selects in the inline (dynamic formset)
        // Select all purchase_order_line selects across the page (handles different inline DOM structure)
        const lineSelects = document.querySelectorAll('select[name*="purchase_order_line"], select[id*="purchase_order_line"]');
        
        if (!poId) {
            // No PO selected - clear all line options
            lineSelects.forEach(function(select) {
                clearLineOptions(select);
            });
            return;
        }

        // Fetch PO lines from server
        fetch('/api/company/ajax/po-lines/?po_id=' + encodeURIComponent(poId))
            .then(function(response) {
                if (!response.ok) throw new Error('Network response was not ok');
                return response.json();
            })
            .then(function(data) {
                if (data.error) {
                    console.error('Error fetching PO lines:', data.error);
                    lineSelects.forEach(function(select) {
                        clearLineOptions(select);
                    });
                    return;
                }

                // Update all line selects with the new options
                lineSelects.forEach(function(select) {
                    updateLineSelect(select, data.lines);
                });
            })
            .catch(function(error) {
                console.error('Error:', error);
                lineSelects.forEach(function(select) {
                    clearLineOptions(select);
                });
            });
    }

    function clearLineOptions(select) {
        // Keep only the empty option
        select.innerHTML = '<option value="">---------</option>';
        select.value = '';
    }

    function updateLineSelect(select, lines) {
        const currentValue = select.value; // Preserve current selection if still valid
        let html = '<option value="">---------</option>';

        lines.forEach(function(line) {
            const description = line.description || '(No description)';
            const qty = line.quantity ? ' (' + line.quantity + ' units)' : '';
            const label = description + qty;
            html += '<option value="' + line.id + '">' + label + '</option>';
        });

        select.innerHTML = html;
        
        // Restore selection if it still exists
        if (currentValue && Array.from(select.options).some(opt => opt.value === currentValue)) {
            select.value = currentValue;
        }
    }

    // Handle dynamic form rows (when user clicks "Add another")
    if (window.django && window.django.jQuery) {
        const $ = window.django.jQuery;

        $(document).on('formset:added', function(e, $row, formsetName) {
            if (formsetName === 'goodreceivinglineitem_set') {
                // New inline row added, hook it up to dynamic filtering
                const newSelect = $row.find('select[id*="purchase_order_line"]')[0];
                if (newSelect) {
                    updatePoLineOptions();
                }
            }
        });
    }

        function updateReceiptTypeVisibility() {
            const receiptType = document.getElementById('id_receipt_type');
            const value = receiptType ? receiptType.value : 'po';

            // Show/hide fieldsets with classes po-only and manual-only
            document.querySelectorAll('.po-only').forEach(function(el) {
                el.style.display = (value === 'po') ? '' : 'none';
            });
            document.querySelectorAll('.manual-only').forEach(function(el) {
                el.style.display = (value === 'manual') ? '' : 'none';
            });

            // Also hide/show the inline section for line items
            const inlineRows = document.querySelectorAll('[id*="goodreceivinglineitem_set-"]');
            inlineRows.forEach(function(r) {
                r.style.display = (value === 'po') ? '' : 'none';
            });
        }
})();
