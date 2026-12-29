import { registry } from "@web/core/registry";
import { openActionsMenu, press } from "./tour_helpers";

// The contacts named here are created by tests/test_bulk_edit_tours.py.
const SELECTED = ["RW Tour 0", "RW Tour 1"];

function selectContacts() {
    return SELECTED.map((name) => ({
        content: `Select ${name}`,
        trigger: `.o_data_row:contains(${name}) .o_list_record_selector input`,
        run: "click",
    }));
}

/** One phone number typed in one row, for all the selected contacts. */
function editPhone() {
    return [
        ...selectContacts(),
        {
            content: "Edit the phone of a selected contact",
            trigger: ".o_data_row:contains(RW Tour 0) td[name=phone]",
            run: "click",
        },
        {
            content: "Type the new number",
            trigger: ".o_selected_row [name=phone] input",
            run: "edit 555 0100 && press Enter",
        },
        // PORT: the confirmation button is "Confirm" here
        press("Confirm"),
    ];
}

function chooseAction(label) {
    return [
        {
            // opened before the control panel counts them all, the menu closes again
            content: "Both contacts are counted as selected",
            // PORT: the class of the selection box here
            trigger: `.o_list_selection_box:contains(${SELECTED.length} selected)`,
        },
        openActionsMenu(),
        {
            content: `Choose ${label}`,
            trigger: `.o_menu_item:contains(/^${label}$/)`,
            run: "click",
        },
    ];
}

/** The rows only leave the list once the server has answered and the list is reloaded. */
const selectedContactsLeft = {
    content: "The selected contacts have left the list",
    trigger: `.o_list_view${SELECTED.map((name) => `:not(:has(.o_data_row:contains(${name})))`).join("")}`,
};

registry.category("web_tour.tours").add("rewindo_bulk_edit", {
    steps: () => [
        ...editPhone(),
        {
            // the row stays in edit mode until the server has answered
            content: "The edit is saved",
            trigger:
                "body:not(:has(.modal)) .o_list_view:not(:has(.o_selected_row)) .o_data_row:contains(RW Tour 1):contains(555 0100)",
        },
    ],
});

registry.category("web_tour.tours").add("rewindo_bulk_edit_refused", {
    steps: () => [
        ...editPhone(),
        {
            content: "The refusal is shown",
            trigger: ".modal-title:contains(Access Error)",
        },
    ],
});

registry.category("web_tour.tours").add("rewindo_bulk_archive", {
    steps: () => [
        ...selectContacts(),
        ...chooseAction("Archive"),
        press("Archive"),
        selectedContactsLeft,
    ],
});

registry.category("web_tour.tours").add("rewindo_bulk_unarchive", {
    steps: () => [
        {
            content: "Open the search menu",
            trigger: ".o_searchview_dropdown_toggler",
            run: "click",
        },
        {
            content: "Show the archived contacts",
            trigger: ".o_filter_menu .o_menu_item:contains(Archived)",
            run: "click",
        },
        {
            content: "Only archived contacts are listed",
            trigger: ".o_list_view:not(:has(.o_data_row:contains(RW Tour 2)))",
        },
        ...selectContacts(),
        ...chooseAction("Unarchive"),
        selectedContactsLeft,
    ],
});
