
$("#fredagsbarmailtekster").change(function () {
    var id = $(this).val();
    $.get("./getfredagsbarmailtext/" + id, function (data) {
        $("#mailtext").val(data);
    });
});

$("#fredagsbarsmstekster").change(function () {
    var id = $(this).val();
    $.get("./getfredagsbarsmstext/" + id, function (data) {
        $("#smstext").val(data);
    });
});

$("#medlemsmailtekster").change(function () {
    var id = $(this).val();
    $.get("./getmedlemsmailtext/" + id, function (data) {
        $("#mailtext").val(data);
    });
});

$("#medlemssmstekster").change(function () {
    var id = $(this).val();
    $.get("./getmedlemssmstext/" + id, function (data) {
        $("#smstext").val(data);
    });
});
