output "instance_public_ip" {
  description = "IP publica del servidor"
  value       = aws_instance.api.public_ip
}

output "api_url" {
  description = "URL temporal de la API (hasta montar HTTPS)"
  value       = "http://${aws_instance.api.public_ip}:8000"
}

output "ssh_command" {
  description = "Comando para conectar por SSH (desde tu IP)"
  value       = "ssh ec2-user@${aws_instance.api.public_ip}"
}
