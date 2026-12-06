<?php
// One-off export of the Australia diary tables from the local MySQL database
// (the 2026 PHP version under /opt/homebrew/var/www/australia2004) to JSON.
// Run once:  php scripts/export_db.php > archive/db_export.json
// Credentials are read from the old site's db_config.php and are never written out.
// The user table (uma_client) and the empty comment tables are left out.

$_SERVER['HTTP_HOST'] = 'localhost';
require '/opt/homebrew/var/www/australia2004/db_config.php';

$m = new mysqli($mysql_host, $mysql_user, $mysql_password, $mysql_database);
$m->set_charset('utf8mb4');

function rows($m, $sql) { return $m->query($sql)->fetch_all(MYSQLI_ASSOC); }

$out = [
  'exported_at' => gmdate('c'),
  'note' => 'Raw snapshot of the aus_* tables. Timestamps are Unix seconds; dates were entered as Finnish local time (Europe/Helsinki).',
  'aus_diary'           => rows($m, 'SELECT id, title, entry, now_playing_text, datetimestamp FROM aus_diary ORDER BY id'),
  'aus_diary_attribute' => rows($m, 'SELECT attribute_id, location_id, amount, datetimestamp FROM aus_diary_attribute ORDER BY datetimestamp, attribute_id'),
  'aus_attribute'       => rows($m, 'SELECT * FROM aus_attribute ORDER BY priority'),
  'aus_attributegroup'  => rows($m, 'SELECT * FROM aus_attributegroup'),
  'aus_location'        => rows($m, 'SELECT * FROM aus_location ORDER BY id'),
  'aus_picture'         => rows($m, 'SELECT id, path, filename, description_fin, description_eng, location_id FROM aus_picture ORDER BY id'),
];

echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES), "\n";
