import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:phishing_detector/main.dart';

void main() {
  testWidgets('Aplikasi phishing detector dapat dibuka',
      (WidgetTester tester) async {
    await tester.pumpWidget(const PhishingDetectorApp());

    expect(find.byType(PhishingDetectorApp), findsOneWidget);
    expect(find.byType(MaterialApp), findsOneWidget);
  });
}