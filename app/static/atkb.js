
// Load the chosen text into the field named by data-target.
// data-load is the route that returns the text (and saves it as the active text).
$("select[data-load]").change(function () {
    var url = "./" + $(this).data("load") + "/" + $(this).val();
    var target = $(this).data("target");
    $.get(url, function (data) {
        $(target).val(data);
    });
});
