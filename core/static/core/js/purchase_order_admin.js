(function () {
    "use strict";

    function getDescriptionInput(stockSelect) {
        const row = stockSelect.closest("tr");
        if (!row) return null;
        return row.querySelector('input[name*="description"], textarea[name*="description"]');
    }

    function markManualEdits(scope) {
        const descFields = scope.querySelectorAll('input[name*="description"], textarea[name*="description"]');
        descFields.forEach(function (field) {
            if (field.dataset.boundManualListener === "1") return;
            field.addEventListener("input", function () {
                field.dataset.autofilled = "0";
            });
            field.dataset.boundManualListener = "1";
        });
    }

    function shouldAutofillDescription(descInput) {
        const value = (descInput.value || "").trim();
        return !value || descInput.dataset.autofilled === "1";
    }

    function autofillFromStockItem(stockSelect) {
        const stockItemId = stockSelect.value;
        const descInput = getDescriptionInput(stockSelect);
        if (!descInput) return;
        if (!stockItemId) return;
        if (!shouldAutofillDescription(descInput)) return;

        fetch("/api/company/ajax/stock-item/?stock_item_id=" + encodeURIComponent(stockItemId))
            .then(function (response) {
                if (!response.ok) throw new Error("Failed to load stock item details");
                return response.json();
            })
            .then(function (payload) {
                if (!payload.item) return;
                const nextText = (payload.item.description || "").trim() || (payload.item.name || "").trim();
                if (!nextText) return;
                descInput.value = nextText;
                descInput.dataset.autofilled = "1";
            })
            .catch(function (err) {
                console.error("Stock item description autofill failed:", err);
            });
    }

    function bindStockItemSelects(scope) {
        const selects = scope.querySelectorAll('select[name*="stock_item"]');
        selects.forEach(function (select) {
            if (select.dataset.boundAutofill === "1") return;
            select.addEventListener("change", function () {
                autofillFromStockItem(select);
            });
            select.dataset.boundAutofill = "1";
        });
    }

    function init(scope) {
        bindStockItemSelects(scope);
        markManualEdits(scope);
        const selects = scope.querySelectorAll('select[name*="stock_item"]');
        selects.forEach(function (select) {
            if (select.value) {
                autofillFromStockItem(select);
            }
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        init(document);

        if (window.django && window.django.jQuery) {
            const $ = window.django.jQuery;
            $(document).on("formset:added", function (e, $row, formsetName) {
                if (formsetName === "line_items") {
                    init($row[0]);
                }
            });
        }
    });
})();
