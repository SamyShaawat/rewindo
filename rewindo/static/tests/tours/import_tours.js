import { inputFiles } from "@web/../tests/legacy/utils";
import { registry } from "@web/core/registry";

// The contacts named here are created by tests/test_import_tours.py.

/** From the contacts list to the preview of an uploaded CSV file. */
function uploadCsv(lines) {
    return [
        {
            content: "Open the actions menu of the contacts list",
            trigger: ".o_list_view .o_cp_action_menus button",
            run: "click",
        },
        {
            content: "Open the import screen",
            trigger: ".o_import_menu",
            run: "click",
        },
        {
            content: "Upload the file",
            // PORT: the upload button is in the control panel here, and the tour
            // helpers have no inputFiles()
            trigger: ".o_control_panel_main_buttons .o_import_file",
            async run() {
                const file = new File([lines.join("\n")], "rw_tour.csv", { type: "text/csv" });
                await inputFiles(".o_control_panel_main_buttons input.o_input_file", [file]);
            },
        },
        {
            content: "Wait for the preview",
            trigger: ".o_import_file_column_cell",
        },
    ];
}

function press(label) {
    return {
        content: `Press ${label}`,
        trigger: `button:contains(/^${label}$/)`,
        run: "click",
    };
}

/** Odoo only opens the imported records after the server has answered. */
function imported(name) {
    return [
        { content: "Import finished", trigger: ".o_breadcrumb:contains(Imported records)" },
        { content: "Records listed", trigger: `.o_list_view .o_data_row:contains(${name})` },
    ];
}

const testSucceeded = {
    content: "Test finished",
    trigger: ".o_import_data_content .alert-info:contains(Everything seems valid.)",
};

const UPDATE_AND_CREATE = [
    "id,name,city",
    "__import__.rw_tour_0,RW Tour 0,New town",
    ",RW Tour New,Else town",
];

registry.category("web_tour.tours").add("rewindo_test_then_import", {
    steps: () => [
        ...uploadCsv(UPDATE_AND_CREATE),
        press("Test"),
        testSucceeded,
        press("Import"),
        ...imported("RW Tour New"),
    ],
});

registry.category("web_tour.tours").add("rewindo_test_only", {
    steps: () => [...uploadCsv(UPDATE_AND_CREATE), press("Test"), testSucceeded],
});

// 60 updates then 60 new contacts: Odoo offers a batch size above 100 rows only.
const MANY_ROWS = ["id,name,city"];
for (let i = 0; i < 60; i++) {
    MANY_ROWS.push(`__import__.rw_tour_${i},RW Tour ${i},New town`);
}
for (let i = 0; i < 60; i++) {
    MANY_ROWS.push(`,RW Tour New ${i},Else town`);
}

registry.category("web_tour.tours").add("rewindo_import_in_batches", {
    steps: () => [
        ...uploadCsv(MANY_ROWS),
        {
            content: "Set the batch size",
            // PORT: 20.0 shows it in debug mode only, 18.0 and 19.0 always
            trigger: "#o_import_batch_limit",
            run: "edit 50 && press Enter",
        },
        press("Import"),
        ...imported("RW Tour"),
    ],
});

registry.category("web_tour.tours").add("rewindo_import_with_error", {
    steps: () => [
        ...uploadCsv([
            "id,city,country_id",
            "__import__.rw_tour_0,New town,France",
            "__import__.rw_tour_1,New town,RW Nowhere",
        ]),
        press("Import"),
        {
            content: "The bad value is reported",
            trigger: ".o_import_data_content .o_import_report:contains(RW Nowhere)",
        },
    ],
});
