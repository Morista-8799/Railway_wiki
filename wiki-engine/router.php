<?php
// MediaWiki + PHP 内置开发服务器路由
// 静态文件直接返回；其余全部交给 index.php。
$root = realpath( __DIR__ . '/mediawiki' );
$path = rawurldecode( parse_url( $_SERVER['REQUEST_URI'], PHP_URL_PATH ) ?: '/' );
$file = realpath( $root . $path );

if ( $path !== '/' && $file && str_starts_with( $file, $root ) && is_file( $file ) ) {
	return false; // 让内置服务器输出静态文件
}

chdir( $root );
$_SERVER['SCRIPT_NAME'] = '/index.php';
require $root . '/index.php';
