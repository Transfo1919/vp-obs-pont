// Télécommande de la projection, Église Bethesda.
// L'appli cherche le pont VideoPsalm sur le Wi-Fi, puis affiche sa page de télécommande.
// Le pont (sur le PC de projection) fait tout le travail : cette appli ajoute seulement
// la recherche du PC, l'écran toujours allumé et les boutons de volume.
import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:wakelock_plus/wakelock_plus.dart';
import 'package:webview_flutter/webview_flutter.dart';

const marine = Color(0xFF0F1D44);
const marine2 = Color(0xFF1B2C5C);
const or = Color(0xFFC8964A);
const orClair = Color(0xFFE2B66E);
const portDecouverte = 8766;
const question = 'BETHESDA-PONT?';

void main() => runApp(const Appli());

class Appli extends StatelessWidget {
  const Appli({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Télécommande',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: marine), useMaterial3: true),
        home: const Recherche(),
      );
}

class Pont {
  final String nom, ip;
  final int port;
  Pont(this.nom, this.ip, this.port);
  String get adresse => 'http://$ip:$port/telecommande';
}

/// Envoie « où est le pont ? » à tout le Wi-Fi et récolte les réponses pendant [duree].
Future<List<Pont>> chercherPonts({Duration duree = const Duration(milliseconds: 1800)}) async {
  final trouves = <String, Pont>{};
  final s = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
  s.broadcastEnabled = true;
  s.listen((ev) {
    if (ev != RawSocketEvent.read) return;
    final d = s.receive();
    if (d == null) return;
    try {
      final m = jsonDecode(utf8.decode(d.data));
      if (m['pont'] == 1) {
        trouves[d.address.address] = Pont('${m['nom']}', d.address.address, (m['port'] as num).toInt());
      }
    } catch (_) {}
  });
  // adresses de diffusion : générale, et celle du réseau du téléphone (certaines box bloquent la générale)
  final cibles = <String>{'255.255.255.255'};
  for (final i in await NetworkInterface.list(type: InternetAddressType.IPv4)) {
    for (final a in i.addresses) {
      final p = a.address.split('.');
      if (p.length == 4 && !a.isLoopback) cibles.add('${p[0]}.${p[1]}.${p[2]}.255');
    }
  }
  final msg = utf8.encode(question);
  for (var essai = 0; essai < 3; essai++) {
    for (final c in cibles) {
      try {
        s.send(msg, InternetAddress(c), portDecouverte);
      } catch (_) {}
    }
    await Future.delayed(Duration(milliseconds: duree.inMilliseconds ~/ 3));
  }
  s.close();
  return trouves.values.toList();
}

/* ---------------- Écran 1 : trouver le PC de projection ---------------- */

class Recherche extends StatefulWidget {
  const Recherche({super.key});
  @override
  State<Recherche> createState() => _RechercheState();
}

class _RechercheState extends State<Recherche> {
  List<Pont> ponts = [];
  bool enCours = false;
  bool premiereFois = true;
  final champ = TextEditingController();

  @override
  void initState() {
    super.initState();
    SharedPreferences.getInstance().then((p) => champ.text = p.getString('derniere') ?? '');
    chercher();
  }

  Future<void> chercher() async {
    setState(() => enCours = true);
    final r = await chercherPonts();
    if (!mounted) return;
    setState(() {
      ponts = r;
      enCours = false;
    });
    // un seul PC trouvé au lancement : on y va directement
    if (premiereFois && r.length == 1) ouvrir(r.first.adresse);
    premiereFois = false;
  }

  Future<void> ouvrir(String adresse) async {
    (await SharedPreferences.getInstance()).setString('derniere', adresse);
    if (!mounted) return;
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => Telecommande(adresse: adresse)));
  }

  void ouvrirChamp() {
    var t = champ.text.trim();
    if (t.isEmpty) return;
    if (!t.startsWith('http')) t = 'http://$t';
    final u = Uri.tryParse(t);
    if (u == null || u.host.isEmpty) return;
    ouvrir(Uri(scheme: 'http', host: u.host, port: u.hasPort ? u.port : 8765, path: '/telecommande').toString());
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: marine,
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(24, 36, 24, 24),
          children: [
            const Text('Télécommande',
                textAlign: TextAlign.center,
                style: TextStyle(fontFamily: 'serif', fontSize: 32, color: Colors.white)),
            const SizedBox(height: 4),
            const Text('Projection · Église Bethesda',
                textAlign: TextAlign.center, style: TextStyle(color: Color(0xFFAAB6D6), fontSize: 15)),
            Center(child: Container(width: 90, height: 3, color: or, margin: const EdgeInsets.symmetric(vertical: 22))),
            Text(
              enCours
                  ? 'Recherche du PC de projection sur le Wi-Fi…'
                  : ponts.isEmpty
                      ? 'Aucun PC de projection trouvé.'
                      : 'Choisis le PC de projection :',
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.white, fontSize: 16),
            ),
            const SizedBox(height: 14),
            if (enCours) const Center(child: CircularProgressIndicator(color: or)),
            for (final p in ponts)
              Card(
                color: marine2,
                margin: const EdgeInsets.only(bottom: 10),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: const BorderSide(color: or)),
                child: ListTile(
                  leading: const Icon(Icons.desktop_windows, color: orClair),
                  title: Text(p.nom, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600)),
                  subtitle: Text(p.ip, style: const TextStyle(color: Color(0xFFAAB6D6))),
                  trailing: const Icon(Icons.chevron_right, color: Colors.white),
                  onTap: () => ouvrir(p.adresse),
                ),
              ),
            if (!enCours && ponts.isEmpty)
              const Padding(
                padding: EdgeInsets.only(bottom: 8),
                child: Text(
                  'Vérifier que le pont est ouvert sur le PC de projection et que ce téléphone est sur le même Wi-Fi.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Color(0xFFC9D3EE), fontSize: 14),
                ),
              ),
            const SizedBox(height: 8),
            if (!enCours)
              Center(
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: or, foregroundColor: const Color(0xFF1B1406),
                      padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 14)),
                  onPressed: chercher,
                  icon: const Icon(Icons.refresh),
                  label: const Text('Chercher encore', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                ),
              ),
            const SizedBox(height: 34),
            const Text('Ou taper l\'adresse affichée dans la fenêtre du pont :',
                style: TextStyle(color: Color(0xFFAAB6D6), fontSize: 13)),
            const SizedBox(height: 8),
            Row(children: [
              Expanded(
                child: TextField(
                  controller: champ,
                  keyboardType: TextInputType.url,
                  style: const TextStyle(color: Colors.white),
                  onSubmitted: (_) => ouvrirChamp(),
                  decoration: InputDecoration(
                    hintText: '192.168.1.20',
                    hintStyle: const TextStyle(color: Color(0xFF6F7FA8)),
                    filled: true,
                    fillColor: marine2,
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                style: IconButton.styleFrom(backgroundColor: marine2),
                onPressed: ouvrirChamp,
                icon: const Icon(Icons.arrow_forward, color: orClair),
              ),
            ]),
          ],
        ),
      ),
    );
  }
}

/* ---------------- Écran 2 : la page de télécommande du pont ---------------- */

class Telecommande extends StatefulWidget {
  final String adresse;
  const Telecommande({super.key, required this.adresse});
  @override
  State<Telecommande> createState() => _TelecommandeState();
}

class _TelecommandeState extends State<Telecommande> {
  static const canal = MethodChannel('bethesda/volume');
  late final WebViewController web;
  String? panne;

  @override
  void initState() {
    super.initState();
    WakelockPlus.enable(); // l'écran reste allumé pendant le culte
    canal.invokeMethod('capturer', true);
    canal.setMethodCallHandler((appel) async {
      if (appel.method == 'touche') {
        web.runJavaScript("typeof envoyer === 'function' && envoyer({action: '${appel.arguments}'})");
      }
    });
    web = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(marine)
      ..setNavigationDelegate(NavigationDelegate(
        onWebResourceError: (e) {
          if (e.isForMainFrame ?? true) setState(() => panne = 'Le PC de projection ne répond pas.');
        },
        onPageFinished: (_) {},
      ))
      ..loadRequest(Uri.parse(widget.adresse));
  }

  @override
  void dispose() {
    WakelockPlus.disable();
    canal.invokeMethod('capturer', false);
    canal.setMethodCallHandler(null);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: marine,
      body: SafeArea(
        child: panne == null
            ? WebViewWidget(controller: web)
            : Center(
                child: Padding(
                  padding: const EdgeInsets.all(28),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    const Icon(Icons.wifi_off, color: orClair, size: 48),
                    const SizedBox(height: 14),
                    Text(panne!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.white, fontSize: 17)),
                    const SizedBox(height: 6),
                    Text(widget.adresse, style: const TextStyle(color: Color(0xFFAAB6D6), fontSize: 13)),
                    const SizedBox(height: 22),
                    FilledButton(
                      style: FilledButton.styleFrom(backgroundColor: or, foregroundColor: const Color(0xFF1B1406)),
                      onPressed: () {
                        setState(() => panne = null);
                        web.loadRequest(Uri.parse(widget.adresse));
                      },
                      child: const Text('Réessayer'),
                    ),
                    TextButton(
                      onPressed: () => Navigator.of(context).pop(),
                      child: const Text('Chercher un autre PC', style: TextStyle(color: orClair)),
                    ),
                  ]),
                ),
              ),
      ),
    );
  }
}
