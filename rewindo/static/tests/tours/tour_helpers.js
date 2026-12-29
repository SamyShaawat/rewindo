// Steps shared by the tours of this folder.

export function press(label) {
    return {
        content: `Press ${label}`,
        trigger: `button:contains(/^${label}$/)`,
        run: "click",
    };
}

export function openActionsMenu() {
    return {
        content: "Open the actions menu of the list",
        trigger: ".o_list_view .o_cp_action_menus button",
        run: "click",
    };
}
